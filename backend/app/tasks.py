"""The task format: an ordered list of typed blocks that the browser lays out on a board.

Text and diagram labels may contain inline LaTeX between dollar signs; write a literal dollar
sign as ``\\$``. Diagram coordinates start at the bottom left, with y pointing up.
"""

import math
import re
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


def check_inline_latex(text: str) -> str:
    parts = re.split(r"(?<!\\)\$", text)
    if len(parts) % 2 == 0:
        raise ValueError("inline LaTeX has an unmatched $")
    if any(not latex.strip() for latex in parts[1::2]):
        raise ValueError("inline LaTeX is empty")
    return text


Coordinate = Annotated[float, Field(ge=0, le=10_000, allow_inf_nan=False)]
Size = Annotated[float, Field(gt=0, le=10_000, allow_inf_nan=False)]
Angle = Annotated[float, Field(ge=0, lt=360, allow_inf_nan=False)]
Position = tuple[Coordinate, Coordinate]
Description = Annotated[str, Field(min_length=1, max_length=1000, pattern=r"\S")]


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
    # Marks available for the question asked in this block.
    marks: Annotated[int, Field(ge=1, le=100)] | None = None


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


class ImageBlock(Model):
    type: Literal["image"]
    # Relative to the frontend's `public/task-images`; never a URL or a path that leaves it.
    path: Annotated[
        str,
        Field(max_length=200, pattern=r"^[a-z0-9-]+(/[a-z0-9-]+)*\.(png|jpg|webp)$"),
    ]
    description: Description
    width: Annotated[int, Field(ge=1, le=10_000)]
    height: Annotated[int, Field(ge=1, le=10_000)]


Block = Annotated[
    TextBlock | FormulaBlock | DiagramBlock | ImageBlock, Field(discriminator="type")
]


class TaskSummary(Model):
    id: Annotated[str, Field(max_length=100, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
    title: Annotated[str, Field(min_length=1, max_length=200)]
    subject: Annotated[str, Field(min_length=1, max_length=100)]
    level: Annotated[str, Field(min_length=1, max_length=100)]


class Task(TaskSummary):
    blocks: Annotated[list[Block], Field(min_length=1, max_length=200)]
