# Content hashing

## Ownership

Planned code path: `backend/src/sync_app/hashing`.

Dependencies: models, storage.

Computes BLAKE3 hashes in bounded workers and manages metadata-keyed cache decisions. Detects file changes during reads and returns unknown when content cannot be accessed.

## First implementation milestone

Implement streaming hashing and validate unchanged, binary, empty and concurrently modified files.

## Work history

Read the [module log](../../logs/hashing.md) before changing this module. Record meaningful changes and verification in that log.
