---
name: working-the-agent-board
description: Add, claim, update, block, unblock and finish tasks in Notes/Agent Board/Agent Board.md, the shared to-do list agents work from. Use when the user says "add this to the agent board", "what's on the board", "pick up a task", "I did X" for something a task waits on, or at the start and end of any session spent on a board task.
---

# Working the agent board

`Notes/Agent Board/Agent Board.md` is the board several agents share. The rules are in `Notes/Agent Board/AGENTS.md`; read it first. This skill is how to follow them without breaking anyone else's edits.

Make every change with the script. It re-reads the file, edits only the task you name, keeps every other byte, and refuses to write if the file changed while it ran (another agent, or Obsidian saving an old copy). Run it from the workspace root:

```bash
python3 -I .claude/skills/working-the-agent-board/scripts/board.py <command> ...
```

Add `--dry-run` to see the change without writing it. Task titles and item text match on a short, case-insensitive fragment; an exact match wins, and a fragment that matches more than one is refused with the list. Each value must be one line.

## Commands

| Command | What it does |
|---|---|
| `list` | Every bucket with its tasks, owner and open item count |
| `check [--agent NAME]` | Tasks whose bucket disagrees with their checklist (see `AGENTS.md`, Keeping it true); exits 1 if any |
| `add TITLE --project P --prompt T --acceptance T --impact T [--cost T] [--depends T] [--priority T]` | New task at the end of `## Backlog`, Agent blank |
| `claim TITLE --agent NAME` | Set Agent and move the task to the end of `## In Progress` |
| `log TITLE TEXT` | Add a done item (`- [x]`) to the task's Progress |
| `log TITLE TEXT --open` | Add a planned step (`- [ ]`) |
| `log TITLE TEXT --blocked` | Add `- [ ] BLOCKED: TEXT` and move the task to `## Blocked` |
| `tick TITLE TEXT` | Tick an open item; ticking the last `BLOCKED:` item moves the task back to `## In Progress` |
| `move TITLE BUCKET` | Move a task to `In Progress`, `Blocked` or `Backlog`; to `Done` only with no open items (use `done`) |
| `done TITLE [--force]` | Move to `## Done`; refuses while items are open unless you pass `--force` |

## Steps

### Starting a session

1. Run `check --agent <your name>`. Fix every problem on your own tasks before new work; mention other agents' problems to the user, and leave their tasks alone.
2. Run `list`. Continue your task in `## In Progress`. If you have none, take the highest task in `## Backlog` you can do without the user's hands or money, and ask the user before you `claim` it unless they already told you to.

### While working

3. Record each finished step with `log` as it lands: what was done and where (file, commit, branch, port). One fact per item.
4. When a planned step is finished, `tick` it. Do not `log` a new "done" line and leave the planned one open; the board has to show the real state.
5. When you need the user (a decision, a login, a purchase): `log ... --blocked`, then ask them in your reply, numbering the question.
6. When the user says they did the thing a task waits on ("I added the key", "it's plugged in"), `tick` that item before you reply to them.

### Finishing

7. When every item in the Acceptance line is true, tick the remaining items and run `done`. Use `--force` only when an open item is no longer needed, and `log` why first.
8. Run `check --agent <your name>` again. It should print `ok`.

### Adding a task for the user

9. Use `add` with every field. Write the Prompt so another agent can act on it without this conversation, and the Acceptance line as something testable. Put a cost as a USD range ending in `Estimate.` unless a note gives the price. The task goes to the end of `## Backlog`; only move it higher if the user says where.

## Rules

- Never edit another agent's task, and never reorder `## Backlog` unless the user asks.
- Never edit the Prompt or Acceptance lines. If one is wrong, `log` an open item saying so and ask the user.
- If the script says the file changed while it ran, run the same command again. Never write the file another way to get around it.
- If the user has the board open in Obsidian while agents edit it, Obsidian can save an old copy over their changes. If a change you made disappears, tell the user and ask them to close the note while agents work.

## Testing the script

`python3 -I -B .claude/skills/working-the-agent-board/scripts/test_board.py` runs its tests on scratch copies of the sample board.
