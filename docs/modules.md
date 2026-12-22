# Module router

Use this index to find the module specification and append-only work log. Logs document implementation actions and handoff state. They are separate from runtime file synchronization history.

| Module | Contract | Development history |
| --- | --- | --- |
| Shared domain models | [Specification](modules/models.md) | [Work log](../logs/models.md) |
| Filesystem and locations | [Specification](modules/storage.md) | [Work log](../logs/storage.md) |
| Directory scanner | [Specification](modules/scanner.md) | [Work log](../logs/scanner.md) |
| Content hashing | [Specification](modules/hashing.md) | [Work log](../logs/hashing.md) |
| Snapshot repository and exchange | [Specification](modules/snapshots.md) | [Work log](../logs/snapshots.md) |
| Snapshot comparison | [Specification](modules/diff.md) | [Work log](../logs/diff.md) |
| Synchronization planner | [Specification](modules/planner.md) | [Work log](../logs/planner.md) |
| Synchronization executor | [Specification](modules/executor.md) | [Work log](../logs/executor.md) |
| Operation history and baselines | [Specification](modules/history.md) | [Work log](../logs/history.md) |
| Local backend API | [Specification](modules/api.md) | [Work log](../logs/api.md) |
| Desktop application | [Specification](modules/desktop.md) | [Work log](../logs/desktop.md) |

## Handoff

Open the specification and latest entries of relevant logs before implementation. If a change spans modules, add one meaningful entry per affected module and summarize the shared decision in the [project log](../LOG.md).

See [project maintenance](../skills/maintain-project/SKILL.md) for entry format, index updates and validation.
