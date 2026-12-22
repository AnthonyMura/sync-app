---
name: maintain-project
description: Maintain Sync App's agent router, module contracts, per-module work logs, project log, backlog and skill registry. Use at session handoff or when adding or changing module ownership or documentation.
---

# Maintain project documentation

## Start work

1. Read the root agent guide and module index. Select the affected modules.
2. Read their specifications and the latest log entries. Check the actual files and tests because logs provide context and recorded verification.
3. Read the architecture or project log when a task changes a shared contract, dependency, persistence design or synchronization policy.

## Record work

Append a new Markdown H2 entry to each affected module log. Use an ISO 8601 timestamp with timezone and a short action title. Include these six bullets:

- Actions: the concrete work and current state.
- Changes: paths or identifiers modified.
- Decisions: why choices were made, including relevant tradeoffs.
- Verification: commands and results, including unrun or failed checks.
- Blockers: unresolved issues, or none.
- Next: the next concrete step and any dependency.

Add entries after a meaningful module change and before handing off unfinished work. Group related actions together. Preserve previous entries and append corrections when required. For shared decisions, cross-module progress or project documentation changes, append one consolidated entry with the same fields to the root project log and link or name the affected module logs. Pure discussion with no project-level decision or change needs no entry.

## Maintain the router

Keep the root agent guide under 40 lines and route tasks to their owning artifacts. Update the module index and add a contract and log together whenever module ownership changes. Add a reusable project skill when a real workflow merits it, and register it in the skills index in the same change.

Update backlog checkboxes only when the acceptance behavior is verified. Record completed work and remaining blocks in the appropriate logs. Run `python tools/check_docs.py` before handoff. If version control is available, pair work entries with the relevant changes, respecting the user's commit instructions.

If a log becomes unwieldy, archive older entries in a linked file in the same log directory. Preserve the active log's specification link and the latest handoff state.
