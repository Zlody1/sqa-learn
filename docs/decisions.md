# Decisions

Why things are the way they are, for when nobody remembers. Each entry gives the choice, the reason,
what was turned down, and when to think again.

**Adding one:** put it at the end with the next number. Don't rewrite old entries when a decision
changes; add a new one and note "Replaced by" on the old one. Small choices that are easy to reverse
don't need an entry.

| # | Decision | Date |
|---|---|---|
| [1](#1-python-and-fastapi-for-the-backend) | Python and FastAPI for the backend | 2026-12-23 |
| [2](#2-one-address-for-the-app-and-the-api) | One address for the app and the API | 2026-12-23 |
| [3](#3-containers-on-an-existing-shared-vm) | Containers on an existing shared VM | 2026-12-23 |
| [4](#4-deploy-without-stored-keys) | Deploy without stored keys | 2026-12-24 |
| [5](#5-stage-logs-as-files-through-the-journal) | Stage logs as files, through the journal | 2026-12-24 |
| [6](#6-a-separate-health-endpoint-hidden-from-the-log) | A separate health endpoint, hidden from the log | 2026-12-24 |
| [7](#7-a-task-is-a-list-of-typed-blocks) | A task is a list of typed blocks | 2026-12-24 |
| [8](#8-the-board-is-a-scrolling-page) | The board is a scrolling page | 2026-12-24 |
| [9](#9-diagram-labels-are-html-on-top-of-svg) | Diagram labels are HTML on top of SVG | 2026-12-25 |
| [10](#10-only-original-tasks-until-we-have-permission) | Only original tasks until we have permission | 2026-12-26 |
| [11](#11-oauth-2-login-without-passwords) | OAuth 2 login, without passwords | 2026-12-26 |
| [12](#12-explanations-are-generated-once-not-per-learner) | Explanations are generated once, not per learner | 2026-12-26 |
| [13](#13-no-separate-vector-database) | No separate vector database | 2026-12-26 |
| [14](#14-features-and-portfolio-before-income) | Features and portfolio before income | 2026-12-26 |
| [15](#15-tickets-first-except-for-documentation) | Tickets first, except for documentation | 2026-12-26 |
| [16](#16-closing-a-ticket-pulls-the-next-one-up) | Closing a ticket pulls the next one up | 2026-12-26 |
| [17](#17-a-task-is-one-zip-file-and-its-answers-arent-secret) | A task is one zip file, and its answers aren't secret | 2026-12-26 |
| [18](#18-the-task-format-stores-each-fact-once) | The task format stores each fact once | 2026-12-27 |
| [19](#19-tasks-are-in-a-folder-on-the-server) | Tasks are in a folder on the server | 2026-12-27 |
| [20](#20-an-answer-holds-all-its-marking-instructions) | An answer holds all its marking instructions | 2026-12-28 |
| [21](#21-past-papers-are-added-with-a-command) | Past papers are added with a command | 2026-12-29 |
| [22](#22-a-skill-turns-past-papers-into-tasks) | A skill turns past papers into tasks | 2026-12-30 |

Not decided yet: [open questions](#open-questions).

## 1. Python and FastAPI for the backend

**Choice:** Python with strict type checking, and React for the frontend.

**Why:** intuition, and the developer is comfortable with Python. It wasn't based on a technical
comparison.

**Turned down:** Go, which was considered first.

**What it also gives us:** Pydantic models describe the task format, check it and produce the API
documentation from one definition. SymPy, proposed for checking maths answers, is also Python.

## 2. One address for the app and the API

**Choice:** the browser calls `/api` on the same address as the page. Vite passes it on in
development, and the frontend container's Nginx does in the deployed version.

**Why:** no cross-origin (CORS) setup, and no address to configure for each environment.

**Remember:** Nginx in the frontend container looks up the backend's address again every 10 seconds
instead of once at startup. Otherwise it would keep calling the old address after the backend
container is replaced.

## 3. Containers on an existing shared VM

**Choice:** two containers run by Docker Compose, on a small Google Cloud VM that already hosts other
sites behind Nginx.

**Why:** no extra monthly cost.

**What follows from it:**

- Containers have memory limits, so a memory leak here is less likely to hurt the other sites.
- The frontend only listens on `127.0.0.1`; the VM's own Nginx handles HTTPS.
- Clean-up scripts remove only this project's images. Never use `docker system prune` there.

**Think again when:** the memory limits get in the way, or a deployment's short interruption matters.

## 4. Deploy without stored keys

**Choice:** GitHub proves its identity to Google Cloud for each run (Workload Identity Federation)
and reaches the VM through Google's tunnel (IAP) with a short-lived SSH certificate (OS Login).

**Why:** the repo is public. With no long-lived key in GitHub, there is none to leak or renew. SSH
only has to be open to Google's tunnel, not to the internet.

**Turned down:** an SSH key or service account key kept as a GitHub secret.

**The price:** the setup in Google Cloud is harder to understand. The README lists every role needed.

## 5. Stage logs as files, through the journal

**Choice:** containers log to the VM's system journal, rsyslog copies their lines to
`/var/log/sqa-stage`, and logrotate keeps 30 days.

**Why:** plain files can be searched with ordinary commands over long periods, without sudo, and with
our own limit. Docker's own logs disappear when a deployment replaces the container.

**Turned down:**

- *Only the journal:* its size limit is shared by everything on the VM, and reading it without sudo
  would show the logs of all sites.
- *The app writing its own files:* it would have to handle rotation and file permissions, and
  `docker logs` would stop being useful.

**Remember:** 30 days is deliberately short, because access logs can contain the IP addresses of
under-18s. The stage settings are in a separate Compose file because Docker Desktop has no journal.

## 6. A separate health endpoint, hidden from the log

**Choice:** the container health check calls `/api/health` every 10 seconds, and successful checks are
left out of the backend log.

**Why:** the first version requested the whole API description, over 100 times larger and growing with
every endpoint. The checks also filled the log and hid real requests.

**Remember:** failed checks, and requests for that address from outside the container, are still
logged. A check that can't connect at all leaves no line; `docker ps` shows it.

## 7. A task is a list of typed blocks

**Choice:** text, formulas, diagrams and images are stored as data, in order. The browser lays them
out. ([#2](https://github.com/Zlody1/sqa-learn/issues/2))

**Why:**

- It fits any screen from 320 px wide, and screen readers can read it.
- Diagrams stored as shapes can be validated, and restyled for another theme.
- An LLM can read and write the same format, so explanations can have their own diagrams.

**Turned down:**

- *Pictures of the questions:* unreadable on phones and for screen readers.
- *HTML or SVG code in the task:* it could run unsafe code, and is hard to validate and restyle.

**Remember:** images are only for photos, maps and things too complex to draw. Image paths can't be
web addresses, so a task can't load anything from another site.

## 8. The board is a scrolling page

**Choice:** a page that scrolls down and looks like a whiteboard.

**Turned down:** a free canvas to pan and zoom, as in whiteboard apps. The page has to be comfortable
to read on a phone, and never scroll sideways.

**Think again when:** learners need to draw their answers.

## 9. Diagram labels are HTML on top of SVG

**Choice:** shapes are SVG and grow with the screen; labels are HTML placed over them.

**Why:** text inside the SVG would shrink with it and become unreadable on a phone. HTML labels keep
their size, and can contain formulas.

**Remember:** a label's size compared with the shapes changes with the screen, so a crowded diagram
can overlap on a phone. The browser tests check for clipped labels at 320 px.

## 10. Only original tasks until we have permission

**Choice:** the repo and site contain only tasks we wrote ourselves, until Qualifications Scotland
(formerly SQA) has replied. ([#21](https://github.com/Zlody1/sqa-learn/issues/21))

**Why:** past papers being public doesn't make them free to reuse. Their guidance says a licence is
needed unless an exception applies, and it isn't clear that a free website is one. Showing their
acknowledgement doesn't count as permission, and photos or texts by others need separate clearance.

**Remember:** this includes screenshots in GitHub issues. Once allowed, the tasks will be shown
openly; we have no wish to hide them.

## 11. OAuth 2 login, without passwords

**Choice:** learners log in through providers they already use. There is no password of our own.
([#17](https://github.com/Zlody1/sqa-learn/issues/17))

**Why:** no passwords to store, leak or reset.

**Remember:** logging in with a provider doesn't prove someone's age, so nothing essential may depend
on it ([#22](https://github.com/Zlody1/sqa-learn/issues/22)).

## 12. Explanations are generated once, not per learner

**Choice:** an LLM writes a task's explanation when the task is added. It is stored with the task, in
the same block format, and shown to everyone. ([#7](https://github.com/Zlody1/sqa-learn/issues/7))

**Why:** the cost grows with the number of tasks and not with learners, and an explanation can be
checked before anyone sees it.

**Turned down:** asking an LLM each time a learner wants help. Feedback on a learner's own answer
would need that, so it is a separate idea with its own cost question
([#19](https://github.com/Zlody1/sqa-learn/issues/19)).

## 13. No separate vector database

**Choice:** when we look for duplicate tasks, store each task's embedding with the task and compare
them in plain Python. ([#23](https://github.com/Zlody1/sqa-learn/issues/23))

**Why:** we expect thousands of tasks, not millions. That is a few megabytes, compared in
milliseconds, with nothing extra to run or pay for.

**Think again when:** there are hundreds of thousands of tasks, or search has to run on every page
view.

## 14. Features and portfolio before income

**Choice:** working features come first, then experience and a portfolio. Income and grants are a
bonus. ([#25](https://github.com/Zlody1/sqa-learn/issues/25))

**What follows from it:** we don't build something only because a fund or customer would pay for it.
Income could also change which copyright rules apply to us (see 10).

## 15. Tickets first, except for documentation

**Choice:** work starts from a GitHub issue. Changes that only touch documentation don't need one.
Everything goes through a branch and a pull request.

**Why:** text changes rarely need planning, so a ticket adds little. Pull requests stay, because every
push to `develop` deploys stage.

## 16. Closing a ticket pulls the next one up

**Choice:** the top priority levels have a limit, and a closed ticket's place is filled from the level
below. The rules are in [CLAUDE.md](../CLAUDE.md#priorities).

**Why:** with new tickets arriving all the time, the lowest level would never move.

**Turned down:** reordering whenever a ticket is added. New ideas always feel important, so they would
keep jumping the queue.

**Think again when:** the limits are often ignored, or keeping the order takes longer than a minute.

## 17. A task is one zip file, and its answers aren't secret

**Choice:** a task is a zip with a required `task.json` and all the media it lists. The tool that
assembles the task writes it, and only the backend reads it. Task files won't be kept in this repo;
the samples are here only during development. ([#8](https://github.com/Zlody1/sqa-learn/issues/8))

**Why:** the first version kept the JSON in the backend and the images in the frontend, so one task was
split across both and nothing checked that they matched.

**Answers:** we don't certify anyone, so accepted answers don't need protecting.

**Turned down:** a folder for each task, to see changes in Git. The files won't live in Git.

**Partly replaced by:** [19](#19-tasks-are-in-a-folder-on-the-server), which keeps the samples here.

**Remember:** the zip is internal. Learners and teachers never see it; the API serves the question and
its media.

## 18. The task format stores each fact once

**Choice:** total marks, answer types and the list of media are worked out from the blocks and answers.
They aren't fields in `task.json`. ([#8](https://github.com/Zlody1/sqa-learn/issues/8),
[specification](task-format.md))

**Why:** a stored copy can disagree with the content, and every tool would have to keep it right.

**Also chosen:** new block and answer types don't raise the format's version number, because existing
tasks stay valid. Only changes that break existing tasks do, and the backend then upgrades older files
as it reads them.

**Remember:** the backend rejects anything it doesn't know, but the page shows a fallback, because a
learner can have an old page open during a deployment.

## 19. Tasks are in a folder on the server

**Choice:** the zip files are in a folder on the VM, mounted read only into the backend container. The
backend notices changed files by itself. ([#12](https://github.com/Zlody1/sqa-learn/issues/12))

**Why:** a task can be added or corrected without a code change or a deployment, at no extra cost.

**Turned down:** task files inside the Docker image, as the first version had.

**Samples:** the 11 original ones stay in the repo, in `sample_tasks/`, for development and tests. This
changes the part of 17 that kept them only during development.

**Remember:**

- Nothing backs up the folder, so keep the originals somewhere else.
- Browsers must ask whether an image changed. When they could keep it for an hour, a corrected task
  showed its new text with the old image.
- Replace files in the folder, never the folder itself: a running container keeps the old one.

## 20. An answer holds all its marking instructions

**Choice:** each answer in a task file stores everything the marking instructions say about its question
part. What has no field of its own goes in `marking_notes`.
([#34](https://github.com/Zlody1/sqa-learn/issues/34), [specification](task-format.md#answers))

**Why:** in the papers analysed for [#15](https://github.com/Zlody1/sqa-learn/issues/15), the right answer
alone often isn't enough to mark a solution. Many maths questions give nothing for it without working.

**Turned down:** storing only accepted answers and a few notes, and adding every answer type at once. The
types not added yet are stored as `text`, without losing instructions.

**Remember:** the backend can't tell when an instruction is missing, so whoever makes the task checks.

## 21. Past papers are added with a command

**Choice:** a command on our own computer checks a whole paper and adds it to a tasks folder.
([#49](https://github.com/Zlody1/sqa-learn/issues/49))

**Why:** the site has no login yet, so anyone could use an upload page.

**Turned down:** an upload page on the site, for now.

**Remember:** the command compares numbers and marks. A person has to compare the content, and the review code
only shows that they said so. The tools that turn PDFs into tasks are still separate.

**Think again when:** there is a login ([#17](https://github.com/Zlody1/sqa-learn/issues/17)), or teachers add
tasks ([#24](https://github.com/Zlody1/sqa-learn/issues/24)).

## 22. A skill turns past papers into tasks

**Choice:** a Claude Code skill in this repo, `.claude/skills/add-past-paper`, has the steps and scripts for
downloading a paper and making its tasks. ([#55](https://github.com/Zlody1/sqa-learn/issues/55))

**Why:** every paper will be added this way, so the steps shouldn't be worked out again each time. Claude reads
the pages as pictures, because the text in the PDFs loses powers, fractions and signs.

**Remember:** the skill holds only the method. Papers and what is made from them stay outside the repo, a person
still compares the questions with the answers, and stage still waits for permission (decision 10).

## Open questions

| Question | Options so far | Where |
|---|---|---|
| Database for progress | Supabase's free plan, or SQLite on the VM | [#9](https://github.com/Zlody1/sqa-learn/issues/9) |
| How learners answer | Website, a chat app through MCP, or both | [#14](https://github.com/Zlody1/sqa-learn/issues/14) |
| Protecting under-18s | Proposed: the same protection for everyone, no age question | [#22](https://github.com/Zlody1/sqa-learn/issues/22) |
| Reading aloud | Browser speech, or stored audio | [#18](https://github.com/Zlody1/sqa-learn/issues/18) |

When one is decided, add an entry above and remove its row.
