# Sync App agent guide

Sync App is a Windows-first, local-first desktop application for comparing and synchronizing project folders across computers, local drives, network shares and cloud-client folders. This is a long-lived project with a full documentation and work-history structure.

## Task router

| Task | Start here |
| --- | --- |
| Understand product scope | [Product requirements](docs/product.md) |
| Architecture and technology | [Architecture](docs/architecture.md) |
| Find module ownership and dependencies | [Module router](docs/modules.md) |
| Resume a module or find its previous actions | [Module router](docs/modules.md), then its linked log |
| Cross-module decisions and project status | [Project log](LOG.md) |
| Choose the next implementation task | [Backlog](backlog/README.md) |
| Update documentation or logging rules | [Project maintenance](skills/maintain-project/SKILL.md) |
| Verify documentation structure | `python tools/check_docs.py` |
| Run application tests | `python tools/test_app.py` |

## Working rules

- Read the relevant module specification and the latest entries of its log before editing. Inspect the current code and tests.
- Keep module boundaries explicit. Coordinate cross-module contract changes and update each affected specification and log.
- After every work session or meaningful implementation step, append an entry to each affected module log. Record actions, decisions, changed paths, verification results, blockers and next steps. Update the project log once per session for cross-module or project-level work.
- Follow the storage and execution invariants in the architecture document. Never write directly to a destination during scanning, comparison or planning.
- Use English for project documentation. Keep implementation changes narrow and test the behavior relevant to the task.
- Run the appropriate tests and the documentation validator before handoff. Record failures accurately.
- Use Git for version control. Commit verified changes and their work-log entries together, keeping commits focused and readable.
