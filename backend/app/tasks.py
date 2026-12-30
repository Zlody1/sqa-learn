"""The task format: what `task.json` holds. `docs/task-format.md` is its specification.

A question is an ordered list of typed blocks that the browser lays out on a board.
Text and diagram labels may contain inline LaTeX between dollar signs; write a literal dollar
sign as ``\\$``. Diagram coordinates start at the bottom left, with y pointing up.
"""

import math
import re
from collections.abc import Iterable, Iterator
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


def check_inline_latex(text: str) -> str:
    parts = re.split(r"(?<!\\)\$", text)
    if len(parts) % 2 == 0:
        raise ValueError("inline LaTeX has an unmatched $")
    if any(not latex.strip() for latex in parts[1::2]):
        raise ValueError("inline LaTeX is empty")
    return text


def check_time(text: str) -> str:
    datetime.fromisoformat(text)
    return text


Coordinate = Annotated[float, Field(ge=0, le=10_000, allow_inf_nan=False)]
Size = Annotated[float, Field(gt=0, le=10_000, allow_inf_nan=False)]
Angle = Annotated[float, Field(ge=0, lt=360, allow_inf_nan=False)]
Position = tuple[Coordinate, Coordinate]
Description = Annotated[str, Field(min_length=1, max_length=1000, pattern=r"\S")]
Name = Annotated[str, Field(min_length=1, max_length=100, pattern=r"\S")]
Slug = Annotated[str, Field(max_length=100, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
Level = Literal["National 3", "National 4", "National 5", "Higher", "Advanced Higher"]
# Kept as text, so it is written back exactly as it was read.
UtcTime = Annotated[
    str,
    Field(
        pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
        json_schema_extra={"format": "date-time"},
    ),
    AfterValidator(check_time),
]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PointShape(Model):
    type: Literal["point"]
    at: Position


class LineShape(Model):
    type: Literal["line"]
    start: Position
    end: Position
    dashed: bool = False
    arrow: bool = False

    @model_validator(mode="after")
    def check_length(self) -> Self:
        if self.start == self.end:
            raise ValueError("a line needs two different ends")
        return self


class PolygonShape(Model):
    type: Literal["polygon"]
    points: Annotated[list[Position], Field(min_length=3, max_length=100)]

    @model_validator(mode="after")
    def check_corners(self) -> Self:
        if len(set(self.points)) != len(self.points):
            raise ValueError("polygon corners must all be different")
        (ax, ay), (bx, by) = self.points[:2]
        if all(
            (bx - ax) * (y - ay) == (by - ay) * (x - ax) for x, y in self.points[2:]
        ):
            raise ValueError("polygon corners must not all be on one line")
        return self


class CircleShape(Model):
    type: Literal["circle"]
    centre: Position
    radius: Size


class ArcShape(Model):
    type: Literal["arc"]
    centre: Position
    radius: Size
    # Degrees counterclockwise from the positive x-axis.
    start_angle: Angle
    end_angle: Angle

    @model_validator(mode="after")
    def check_sweep(self) -> Self:
        if self.start_angle == self.end_angle:
            raise ValueError("an arc needs two different angles")
        return self


class LabelShape(Model):
    type: Literal["label"]
    at: Position
    text: Annotated[
        str,
        Field(min_length=1, max_length=60, pattern=r"\S"),
        AfterValidator(check_inline_latex),
    ]
    # Where the text goes relative to `at`.
    placement: Literal["centre", "above", "below", "left", "right"] = "centre"


Shape = Annotated[
    PointShape | LineShape | PolygonShape | CircleShape | ArcShape | LabelShape,
    Field(discriminator="type"),
]

_CARDINALS: tuple[tuple[float, float, float], ...] = (
    (0.0, 1.0, 0.0),
    (90.0, 0.0, 1.0),
    (180.0, -1.0, 0.0),
    (270.0, 0.0, -1.0),
)


def _arc_extent(shape: ArcShape) -> list[Position]:
    cx, cy = shape.centre
    r = shape.radius
    sweep = (shape.end_angle - shape.start_angle) % 360
    points = [
        (
            cx + r * math.cos(math.radians(angle)),
            cy + r * math.sin(math.radians(angle)),
        )
        for angle in (shape.start_angle, shape.end_angle)
    ]
    for angle, dx, dy in _CARDINALS:
        if 0 < (angle - shape.start_angle) % 360 < sweep:
            points.append((cx + r * dx, cy + r * dy))
    return points


def extent(shape: Shape) -> list[Position]:
    """Points that must be inside the diagram for the whole shape to be inside."""
    match shape:
        case PointShape() | LabelShape():
            return [shape.at]
        case LineShape():
            return [shape.start, shape.end]
        case PolygonShape():
            return shape.points
        case CircleShape():
            (x, y), r = shape.centre, shape.radius
            return [(x - r, y - r), (x + r, y + r)]
        case ArcShape():
            return _arc_extent(shape)


class TextBlock(Model):
    type: Literal["text"]
    text: Annotated[
        str,
        Field(min_length=1, max_length=5000, pattern=r"\S"),
        AfterValidator(check_inline_latex),
    ]
    # Marks available for the question asked in this block, which makes it a question part.
    marks: Annotated[int, Field(ge=1, le=100)] | None = None
    # Links the part to its answer. Learners see the text, so "(a)" belongs there too.
    part: Slug | None = None

    @model_validator(mode="after")
    def check_part(self) -> Self:
        if self.part is not None and self.marks is None:
            raise ValueError("a question part needs marks")
        return self


class FormulaBlock(Model):
    type: Literal["formula"]
    latex: Annotated[str, Field(min_length=1, max_length=2000, pattern=r"\S")]


class DiagramBlock(Model):
    type: Literal["diagram"]
    description: Description
    width: Size
    height: Size
    shapes: Annotated[list[Shape], Field(min_length=1, max_length=200)]

    @model_validator(mode="after")
    def check_shapes_fit(self) -> Self:
        for index, shape in enumerate(self.shapes):
            if any(
                not (0 <= x <= self.width and 0 <= y <= self.height)
                for x, y in extent(shape)
            ):
                raise ValueError(f"shape {index} ({shape.type}) is outside the diagram")
        return self


class MediaBlock(Model):
    """A block that shows a file from the task's zip. New media types extend this."""

    path: str


class ImageBlock(MediaBlock):
    type: Literal["image"]
    # A path inside the zip; never a URL or a path that leaves it.
    path: Annotated[
        str,
        Field(max_length=200, pattern=r"^[a-z0-9-]+(/[a-z0-9-]+)*\.(png|jpg|webp)$"),
    ]
    description: Description
    width: Annotated[int, Field(ge=1, le=10_000)]
    height: Annotated[int, Field(ge=1, le=10_000)]


ContentBlock = Annotated[
    TextBlock | FormulaBlock | DiagramBlock | ImageBlock, Field(discriminator="type")
]


def _has_marks(blocks: Iterable[ContentBlock]) -> bool:
    return any(isinstance(b, TextBlock) and b.marks is not None for b in blocks)


class Option(Model):
    blocks: Annotated[list[ContentBlock], Field(min_length=1, max_length=10)]


class ChoiceBlock(Model):
    """The options of a multiple choice question, lettered A, B, C... in order."""

    type: Literal["choice"]
    # The question part it belongs to; left out when the question has only one part.
    part: Slug | None = None
    options: Annotated[list[Option], Field(min_length=2, max_length=10)]

    @model_validator(mode="after")
    def check_options(self) -> Self:
        if any(_has_marks(option.blocks) for option in self.options):
            raise ValueError("an option can't have marks")
        return self

    @property
    def letters(self) -> str:
        return OPTION_LETTERS[: len(self.options)]


OPTION_LETTERS = "ABCDEFGHIJ"

Block = Annotated[
    TextBlock | FormulaBlock | DiagramBlock | ImageBlock | ChoiceBlock,
    Field(discriminator="type"),
]


Note = Annotated[
    str,
    Field(min_length=1, max_length=2000, pattern=r"\S"),
    AfterValidator(check_inline_latex),
]


class CommonResponse(Model):
    """What learners often write, and the marks it earns."""

    response: Note
    marks: Annotated[int, Field(ge=0, le=100)]
    # What happens to each mark of the part, in order. A mark is followed through when
    # it is earned by working correctly from an earlier mistake.
    awarded: Annotated[
        list[Literal["earned", "followed_through", "lost", "missing"]],
        Field(max_length=100),
    ] = []

    @model_validator(mode="after")
    def check_awarded(self) -> Self:
        earned = [
            mark for mark in self.awarded if mark in ("earned", "followed_through")
        ]
        if self.awarded and len(earned) != self.marks:
            raise ValueError("awarded doesn't add up to marks")
        return self


class BaseAnswer(Model):
    """Every answer holds all the marking instructions for its question part."""

    # The question part it belongs to; left out when the question has only one part.
    part: Slug | None = None
    # A model answer to show, for example a drawing.
    expected: Annotated[list[ContentBlock], Field(max_length=50)] = []
    # Responses that earn nothing, but don't spoil a right answer next to them.
    not_accepted: Annotated[list[Note], Field(max_length=50)] = []
    # Statements that lose the marks even next to a right answer.
    cancelling: Annotated[list[Note], Field(max_length=50)] = []
    common_responses: Annotated[list[CommonResponse], Field(max_length=50)] = []
    # Every instruction that has no field of its own.
    marking_notes: Annotated[list[Note], Field(max_length=50)] = []

    @model_validator(mode="after")
    def check_expected(self) -> Self:
        if _has_marks(self.expected):
            raise ValueError("an expected answer can't have marks")
        return self

    def check_marks(self, marks: int) -> None:
        """Raise ValueError if the answer can't be right for a part with these marks."""
        for common in self.common_responses:
            if common.marks > marks:
                raise ValueError(f"a common response earns more than {marks} marks")
            if common.awarded and len(common.awarded) != marks:
                raise ValueError(f"awarded needs one entry for each of {marks} marks")


class Mark(Model):
    # Why the mark is given, whatever way the learner writes it.
    reason: Note
    # What earns it in this task.
    example: Note | None = None


class Method(Model):
    name: Name | None = None
    # One entry for each mark, in order.
    marks: Annotated[list[Mark], Field(min_length=1, max_length=100)]


class WorkedAnswer(BaseAnswer):
    """An answer whose working can earn marks."""

    # Different ways to earn all the marks; a learner is marked on one of them.
    methods: Annotated[list[Method], Field(max_length=10)] = []
    # Marks for a right answer on its own; all of them when left out.
    marks_without_working: Annotated[int, Field(ge=0, le=100)] | None = None

    def check_marks(self, marks: int) -> None:
        super().check_marks(marks)
        if any(len(method.marks) != marks for method in self.methods):
            raise ValueError(f"every method needs one entry for each of {marks} marks")
        if (self.marks_without_working or 0) > marks:
            raise ValueError(f"marks_without_working is over the part's {marks} marks")


class AcceptedNumber(Model):
    value: Annotated[float, Field(allow_inf_nan=False)]
    # How far from `value` an answer may be and still be accepted.
    tolerance: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 0
    unit: Annotated[str, Field(min_length=1, max_length=50, pattern=r"\S")] | None = (
        None
    )


class NumberAnswer(WorkedAnswer):
    type: Literal["number"]
    accepted: Annotated[list[AcceptedNumber], Field(min_length=1, max_length=50)]
    # A unit that is given always has to be right; this says whether it can be left out.
    unit_required: bool = False

    @model_validator(mode="after")
    def check_unit(self) -> Self:
        if self.unit_required and any(number.unit is None for number in self.accepted):
            raise ValueError("a required unit must be given for every accepted number")
        return self


class TextAnswer(WorkedAnswer):
    type: Literal["text"]
    accepted: Annotated[list[Note], Field(max_length=50)] = []

    @model_validator(mode="after")
    def check_markable(self) -> Self:
        if not (self.accepted or self.expected or self.methods or self.marking_notes):
            raise ValueError(
                "a text answer needs accepted or expected answers, methods or notes"
            )
        return self


PointMarks = Annotated[int, Field(ge=0, le=100)]


class Point(Model):
    # Different ways to make the same point.
    accepted: Annotated[list[Note], Field(min_length=1, max_length=20)]
    marks: Annotated[int, Field(ge=1, le=100)] = 1
    # What the point is about, such as words quoted from a passage. Any one is enough.
    references: Annotated[list[Note], Field(max_length=20)] = []
    # Marks for giving a reference, on top of the marks for the point.
    reference_marks: PointMarks = 0

    @model_validator(mode="after")
    def check_references(self) -> Self:
        if self.reference_marks and not self.references:
            raise ValueError("reference_marks needs references")
        return self


class PointsAnswer(BaseAnswer):
    """Any of the points earn marks, until the part has no marks left."""

    type: Literal["points"]
    points: Annotated[list[Point], Field(min_length=1, max_length=50)]

    def check_marks(self, marks: int) -> None:
        super().check_marks(marks)
        if sum(point.marks + point.reference_marks for point in self.points) < marks:
            raise ValueError(f"the points can't earn all {marks} marks")


class ChoiceAnswer(BaseAnswer):
    type: Literal["choice"]
    # The learner has to choose all of these and nothing else.
    correct: Annotated[
        list[Annotated[str, Field(pattern=r"^[A-J]$")]],
        Field(min_length=1, max_length=10),
    ]

    @model_validator(mode="after")
    def check_correct(self) -> Self:
        if len(set(self.correct)) != len(self.correct):
            raise ValueError("correct options must all be different")
        return self


Answer = Annotated[
    NumberAnswer | TextAnswer | PointsAnswer | ChoiceAnswer,
    Field(discriminator="type"),
]


class Step(Model):
    blocks: Annotated[list[ContentBlock], Field(min_length=1, max_length=50)]


class TaskSummary(Model):
    id: Slug
    title: Annotated[str, Field(min_length=1, max_length=200, pattern=r"\S")]
    subject: Name
    level: Level


class TaskListItem(TaskSummary):
    """A task in the list, with its topics and the past paper it is from, if any."""

    topics: list[str]
    year: int | None
    paper: str | None
    question_number: str | None


class TaskQuestion(TaskSummary):
    """What a learner gets: the question without its answers and explanation."""

    blocks: list[Block]
    # Where a past paper question is from, with its acknowledgement; None for others.
    source: str | None


class TaskAnswers(Model):
    """What a learner gets when they ask for the answers, in the order of the parts."""

    answers: list[Answer]


FORMAT_VERSION = 1


class Task(TaskSummary):
    format_version: Literal[1]
    topics: Annotated[list[Name], Field(min_length=1, max_length=20)]
    # The past paper the question is from; left out for original tasks.
    year: Annotated[int, Field(ge=1900, le=2100)] | None = None
    paper: Name | None = None
    question_number: Annotated[str, Field(pattern=r"^[0-9A-Za-z()]{1,20}$")] | None = (
        None
    )
    source: (
        Annotated[str, Field(min_length=1, max_length=500, pattern=r"\S")] | None
    ) = None
    # Who wrote the task, such as a teacher; a name to show, never contact details.
    author: Name | None = None
    modified: UtcTime
    question: Annotated[list[Block], Field(min_length=1, max_length=200)]
    answers: Annotated[list[Answer], Field(min_length=1, max_length=50)]
    explanation: Annotated[list[Step], Field(max_length=50)] = []

    @model_validator(mode="after")
    def check_topics(self) -> Self:
        if len(set(self.topics)) != len(self.topics):
            raise ValueError("topics must all be different")
        return self

    @model_validator(mode="after")
    def check_source(self) -> Self:
        if self.from_paper and self.source is None:
            raise ValueError("a past paper task needs a source")
        return self

    @model_validator(mode="after")
    def check_parts(self) -> Self:
        parts = [block.part for block in self._parts()]
        if len(parts) > 1 and None in parts:
            raise ValueError("every part needs a name when there are several")
        if len(set(parts)) != len(parts):
            raise ValueError("part names must all be different")
        if [answer.part for answer in self.answers] != parts:
            raise ValueError(
                "answers must match the question blocks with marks, in the same order"
            )
        return self

    @model_validator(mode="after")
    def check_marks(self) -> Self:
        for answer, block in zip(self.answers, self._parts(), strict=True):
            answer.check_marks(block.marks or 0)
        return self

    @model_validator(mode="after")
    def check_choices(self) -> Self:
        blocks = [block for block in self.question if isinstance(block, ChoiceBlock)]
        answers = [
            answer for answer in self.answers if isinstance(answer, ChoiceAnswer)
        ]
        letters = {block.part: block.letters for block in blocks}
        if len(letters) != len(blocks) or letters.keys() != {a.part for a in answers}:
            raise ValueError("each choice answer needs one choice block, and no others")
        for answer in answers:
            if not set(answer.correct) <= set(letters[answer.part]):
                raise ValueError("a correct option isn't in the choice block")
        return self

    @model_validator(mode="after")
    def check_explanation(self) -> Self:
        if any(_has_marks(step.blocks) for step in self.explanation):
            raise ValueError("an explanation can't have marks")
        return self

    def _parts(self) -> Iterator[TextBlock]:
        for block in self.question:
            if isinstance(block, TextBlock) and block.marks is not None:
                yield block

    # Worked out instead of stored, so they can't disagree with the content.

    @property
    def from_paper(self) -> bool:
        return (self.year, self.paper, self.question_number) != (None, None, None)

    @property
    def marks(self) -> int:
        return sum(block.marks or 0 for block in self._parts())

    @property
    def part_marks(self) -> list[tuple[str | None, int]]:
        return [(block.part, block.marks or 0) for block in self._parts()]

    @property
    def answer_types(self) -> set[str]:
        return {answer.type for answer in self.answers}

    @property
    def media(self) -> set[str]:
        steps = (block for step in self.explanation for block in step.blocks)
        expected = (block for answer in self.answers for block in answer.expected)
        options = (
            block
            for choice in self.question
            if isinstance(choice, ChoiceBlock)
            for option in choice.options
            for block in option.blocks
        )
        return {
            block.path
            for block in (*self.question, *options, *expected, *steps)
            if isinstance(block, MediaBlock)
        }
