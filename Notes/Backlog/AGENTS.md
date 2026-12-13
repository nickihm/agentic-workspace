---
type: Folder Guide
title: Notes/Backlog Folder Guide
description: 'Agent backlog rules: one file of tasks in four status buckets that the user adds to and agents claim, update, and finish.'
tags:
- folder-guide
- backlog
---

# Backlog

The backlog lives in one file, `Backlog for Agents.md`. The user adds tasks. Agents claim them, record progress, and move them to Done. Read this whole page before editing the file, and load the `working-the-backlog` skill: its script makes the edits below safely.

## Layout

- `## <Status>` sections are the buckets, in this fixed order: `In Progress`, `Blocked`, `Backlog`, `Done`. Keep all four even when empty.
- `### <Task title>` is one task. Its status is the bucket it sits in. Nothing else carries status.
- Order is priority. Within `## Backlog`, the first task is the most important and the last is the least. Pick the highest task you can work on. Only the user reorders the bucket, or an agent the user asks to.
- Under each task, these field lines in this order:
  - `- **Project:**` short slug, lowercase with hyphens (`website-refresh`)
  - `- **Agent:**` the name of the agent that owns it, blank until claimed
  - `- **Prompt:**` what the user asked for, in full
  - `- **Acceptance:**` how we know it is done
  - `- **Expected impact:**` the value the user gets when it is done, in one to three sentences. What changes day to day, and what it unlocks. Not a restatement of the prompt.
  - `- **Cost:**` purchases or paid services the task needs, in USD. `$0` if none. Cite the source note when one exists, otherwise give a range and end with `Estimate.` A cost here is not approval to spend; the user approves spending separately.
  - `- **Depends on:**` optional; another task title, or a plain-text condition
  - `- **Priority:**` optional; why the task sits where it does in `## Backlog` (value, cost, effort, prerequisites). No rank number: the order of the bucket is the rank. Whoever reorders the bucket updates the reasons.
- Optional progress block: a line `**Progress**`, then a `- [ ]` / `- [x]` checklist. Planned steps are `- [ ]` items; blockers are `- [ ] BLOCKED: ...` items.
- No headings deeper than `###`. No sections outside the four buckets. The Obsidian outline pane is the board, and extra headings clutter it.

## How to use it

1. Read `Backlog for Agents.md` immediately before every edit. Do not work from a copy you read earlier in the session.
2. Claim a task: set **Agent** to your name and move the whole `###` section (title through the end of its checklist) to the end of `## In Progress`.
3. Record progress in the task's checklist under `**Progress**`. One line per fact: what was done, where (file, commit, branch, port), and anything the next agent needs. Add the `**Progress**` line yourself if the task has none.
4. When a planned step or a `BLOCKED:` item is finished, by you or by the user, tick that existing line (`- [ ]` to `- [x]`). Do not leave it open and append a new "done" line below it: the board must show the real state, not only a log.
5. Stuck on something outside your control (needs the user, a purchase, a login): move the section to `## Blocked` and add a checklist item that starts with `BLOCKED:` and says what unblocks it. When the last open `BLOCKED:` item is ticked, move the task back to `## In Progress` in the same edit.
6. Done: every item in the Acceptance line is true. Move the section to `## Done`. Leave the checklist; it is the record.
7. When the user tells you they did something a task was waiting on, update the task before you reply.
8. Do not edit the Prompt or Acceptance lines. If they are wrong, add a checklist item saying so and ask the user.
9. Do not rename tasks, reorder other tasks, or touch any section but your own. Reordering `## Backlog` changes priority, so leave it to the user.

## Keeping it true

Run the skill's `check` at the start and end of every work session. It reports tasks whose bucket disagrees with their checklist: in `## Blocked` with no open `BLOCKED:` item, in `## In Progress` or `## Done` with one still open, in `## Done` with open items, claimed tasks in `## Backlog`, unclaimed tasks in progress, and missing or out-of-order field lines. Fix what it reports on your own tasks and mention the rest to the user.

## Editing safely alongside other agents

Several agents edit this file in the same day, each on a different task. The risks are two: whole-file rewrites that overwrite someone else's change, and Obsidian saving a stale buffer over an agent's edit.

- Make targeted edits (the exact lines you change) rather than rewriting the file. A rewrite from a stale read drops every edit made since that read.
- Edit, then verify: read the file back and confirm your change and the other tasks are intact.
- Keep each edit small and quick. Do not hold the file open between reading and writing while doing other work. The skill's script checks that the file did not change between its read and its write.
- When moving a section, move the exact text; do not retype it.
- If your edit fails because the text has changed, re-read and try again. Never force it.
- Obsidian may write non-breaking spaces into the file. If an exact-match edit fails for no visible reason, that is why; match on a shorter unique string or use the script.

## Adding tasks

The user adds tasks, or asks an agent to. New tasks go at the end of `## Backlog` (lowest priority) unless the user says where, with all field lines, Agent blank. Write the Prompt as a complete brief an agent can act on without the chat history, and the Acceptance line as something testable.
