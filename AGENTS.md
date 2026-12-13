---
type: Folder Guide
title: Workspace Guide
description: 'Workspace guide for agents: folder layout, notes conventions, apps and ports, skills, git workflow, and how to customize the template.'
tags:
- folder-guide
- workspace
---

# AGENTS.md

This file gives AI coding agents the context they need to work in this workspace. Read it first, every time.

## What this workspace is

One folder, one git repo, one Obsidian vault. It holds a personal knowledge base, the code projects you work on, and an inbox/outbox for files that move in and out.

```
workspace/
├── AGENTS.md          # This file
├── .claude/           # Agent config: skills/, agents/ (app-architect, app-developer, pr-reviewer, qa-reviewer), settings
├── .obsidian/         # Obsidian vault config (the vault root is this folder)
├── Apps/              # Code projects, one git repo per subdirectory
│   └── PORTS.md       # Port inventory for every app and service on this machine
├── Assets/            # Reusable material: Templates/ for documents (see its AGENTS.md), Samples/ for example emails and messages
├── Inbox/             # Where screenshots and downloads land (set up by setup-inbox); not tracked
├── Notes/             # Knowledge base (PARA method, Obsidian markdown)
│   ├── AGENTS.md      # Index of the knowledge base; read it before working in Notes/
│   ├── Agent Board/   # Agent Board.md: tasks agents claim, update and finish
│   ├── Daily/         # Weekly notes, Long Term.md, Top of Mind.md
│   ├── Accounts/      # One folder per client, employer, or organization, each with an Assets/ folder
│   ├── Projects/      # Work with an end date and an outcome, each with an Assets/ folder
│   ├── Areas/         # Ongoing responsibilities with no end date, each with an Assets/ folder
│   ├── Resources/     # Reference material by topic
│   └── Archive/       # Finished or inactive items from the other folders
└── Outbox/            # Files produced for someone else (reports, exports, deliverables)
```

The workspace root is a git repo. It tracks `AGENTS.md`, `.claude/`, `.obsidian/`, `Notes/`, `Outbox/`, and `Apps/PORTS.md`. `Inbox/` is tracked as an empty folder only; its files stay local until they are filed. Each directory under `Apps/` is its own git repo with its own remote; the root `.gitignore` excludes them, except `Apps/sample-app/`, which ships with the template as a working example.

## Notes

`Notes/` is an Obsidian vault organized by the PARA method. The index is `Notes/AGENTS.md`. It lists every top-level folder and what it is for.

- Weekly notes live in `Notes/Daily/`, one file per ISO week (`YYYY-WN.md`, no zero-padding).
- `Notes/Daily/Long Term.md` is a table with one row per week and one column per life area. It is the week-level calendar.
- `Notes/Daily/Top of Mind.md` is the running summary: priorities first, then one block per account, area, and project with the latest activity and open to-dos.
- Name new folders and documents in Title Case with spaces, not kebab-case.
- Every markdown file starts with YAML frontmatter in the Open Knowledge Format (OKF), the format OpenWiki uses, so agents can find a note by its type and description without reading it. The fields and the types this workspace uses are in `Notes/AGENTS.md`. Repository `README.md` files are the exception, because GitHub would render the frontmatter as a table.
- Every folder has an `AGENTS.md` that says what it holds and how to work in it. Read it before working in a folder, and add one to every folder you create (a new account, project, area, or resource topic).
- Obsidian may write non-breaking spaces into files. When an exact-match edit fails, use a script instead of the editor.

## Agent Board

`Notes/Agent Board/Agent Board.md` is the shared list of work for agents: four buckets (`In Progress`, `Blocked`, `Backlog`, `Done`), one `###` section per task, priority by order. The user adds tasks; agents claim one, log progress in its checklist, and move it as its state changes. The rules are in `Notes/Agent Board/AGENTS.md`. Make every edit with the `working-the-agent-board` skill's script, which changes only your task and refuses to overwrite another agent's edit.

## Apps

Each directory under `Apps/` is a separate code project and a separate git repo, named in kebab-case (`Apps/expense-tracker/`). Navigate into the right one before running git commands. Each app has a `README.md` (what it is, how to run and test it, where its log is) and an `ARCHITECTURE.md` (written by the `app-architect` agent). Build and change apps with the `building-apps` skill; add a short entry below when an app is stable enough to describe.

| App | Folder | Stack | Run | Test |
|---|---|---|---|---|
| Sample App (delete once you have your own) | `Apps/sample-app/` | Python standard library, one HTML page, JSON file | `python3 app.py` (port 8400) | `python3 -m unittest -v` |

## Ports

`Apps/PORTS.md` lists every TCP port an app or service on this machine binds, and the free blocks for new ones. Keep it current:

- Before choosing a port for anything new, read `Apps/PORTS.md` and pick from a free block. Confirm with `lsof -nP -iTCP -sTCP:LISTEN`.
- Any change that adds, removes, or moves a port updates `Apps/PORTS.md` in the same commit.
- When you find a port in use that `Apps/PORTS.md` does not list, add it.

## Inbox and Outbox

- `Inbox/` is where files arrive. `setup-inbox` points the computer's screenshots and browser downloads here. `inbox-processing` files them into `Notes/` or `Apps/`, then deletes the original. An empty inbox is the goal.
- Screenshots are filed into the `Assets/` folder of the account, area, or project they belong to, matched by the meeting happening when they were taken and by what they show, and embedded in that note's log.
- `Outbox/` is where finished deliverables go so they are easy to find and send. Do not use it as working storage.

## Skills

Skills live in `.claude/skills/<name>/SKILL.md`. Load the matching skill before starting a task it covers.

| Skill | Use when |
|---|---|
| `starting-a-new-week` | Weekly rollover, usually on a Sunday. Runs the three below in order. |
| `new-week-file` | Create next week's `Notes/Daily/YYYY-WN.md` with carry-forward and Long Term items. |
| `archive-week` | Move finished week files and Long Term rows into `Notes/Daily/Archive/`. |
| `weekly-calendar-sync` | Add the week's calendar events under the day bullets. |
| `determining-top-of-mind` | Rebuild `Notes/Daily/Top of Mind.md` from open highlights in account, area, and project notes. |
| `prioritizing-tasks` | Sort Top of Mind to-dos with the Eisenhower matrix, estimate time, and timebox them in the week file and calendar. |
| `completing-tasks` | Mark a task done in `Top of Mind.md` and strike its highlight in the source note. |
| `setup-inbox` | Point screenshots and browser downloads at `Inbox/`. Run once per machine. |
| `inbox-processing` | File everything in `Inbox/` into the right note, account, or calendar. Screenshots go to the matching `Assets/` folder and log. |
| `meeting-prepper` | Write a dated prep entry in an account, area, or project note before a meeting. |
| `opening-notes` | Open a note in Obsidian by name. |
| `drafting-email` | Draft an email in the user's voice, matched to `Assets/Samples/Emails/`. |
| `collect-email-important` | Log email addressed to the user or needing a follow-up in the matching account, area, or project log. |
| `collect-email-newsletters` | Digest newsletters that arrived since the last run into a dated note. |
| `researching` | Answer a question from primary sources with citations. |
| `architecture-diagram` | Draw architecture, data flow, network, and deployment diagrams as draw.io files. |
| `building-decks` | Build a `.pptx` from a template in `Assets/Templates/`. |
| `financial-modeling` | Build a cost, price, or financial model as an Excel workbook with live formulas. |
| `building-apps` | Build or change an app in `Apps/`: architect designs (large model), developer builds (small or medium model), reviewer and QA check. |
| `reviewing-changes` | Review a pull request, branch, or uncommitted changes in an app with the `pr-reviewer` agent (large model). |
| `managing-branches` | Branch, commit, push, open, update, and merge pull requests. |
| `working-the-agent-board` | Add, claim, update, block, unblock and finish tasks in `Notes/Agent Board/Agent Board.md`. Run its `check` at the start and end of a session. |

Agents live in `.claude/agents/<name>.md`, each with its model set: `app-architect` and `pr-reviewer` use a large model, `app-developer` a medium one, and `qa-reviewer` a medium one.

## Git workflow

The root repo and every app repo use the same rules.

- Never push directly to `main` unless the user asks for it on a specific change. Use feature branches and pull requests.
- Branch names: `feature/`, `fix/`, `refactor/`, `docs/`, `chore/` plus a short kebab-case description.
- Write commit messages and PR bodies to a file and pass them with `git commit -F` or `--body-file`. Heredocs inside command substitution break on parentheses.
- Pass `--repo` to every `gh` command.
- For a run of small related changes in one session, keep them on one branch and one PR.
- Merge with a merge commit, then check out `main` and pull.
- Never commit secrets, credentials, `.env` files, databases, or personal data about other people.

## Coding guidelines

Make only the requested changes and do not alter other functionality. Implement a simple solution with as few lines modified as possible. Do not implement workarounds. Use best practices and native standards where applicable.

## Customizing this template

1. Replace the sample content in `Notes/Accounts/`, `Notes/Areas/`, `Notes/Projects/`, `Notes/Daily/`, and `Notes/Agent Board/Agent Board.md` with your own.
2. Fill the Apps table above and `Apps/PORTS.md` as you add projects.
3. Set the category columns in `Notes/Daily/Long Term.md` to your own life areas and extend the table with `.claude/skills/archive-week/scripts/long_term_rows.py`.
4. Create `Notes/Daily/Calendars.md` if you use `weekly-calendar-sync` or `prioritizing-tasks`, and `Notes/Daily/Important Email.md` if you use `collect-email-important`. Each skill offers to create its file on first run.
5. Add your document templates (`.pptx`, `.docx`, `.xlsx`) to `Assets/Templates/`.
6. Run the `setup-inbox` skill so screenshots and downloads land in `Inbox/`.
