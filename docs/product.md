# Product requirements

## Purpose

A user works in different folders on several computers and needs to determine which files changed, selectively transfer them and maintain local backups or team folders. Sync App records directory states as snapshots and makes differences visible before copying.

## Storage model

A project has any number of registered locations. Each location has a stable ID, device ID, user-defined name, root path and optional role such as working copy, team share or backup. Identical paths on different devices are distinct locations. A machine may have several locations on the same drive or on different drives.

All storage uses ordinary accessible filesystem paths, including Yandex Disk, OneDrive, external drives and network shares. Cloud synchronization itself remains the responsibility of the installed cloud client. Direct cloud APIs are outside the initial scope.

## MVP workflow

1. Create a project and register source, destination and optional snapshot exchange folders.
2. Scan an accessible location and create a snapshot with relative paths, types, sizes, timestamps and content hashes.
3. Compare two locations or historical snapshots, including an offline location whose snapshot is available.
4. Review added, modified, deleted, unchanged, moved, conflicting and unreadable entries.
5. Produce a synchronization plan for selected entries and review the exact operations.
6. Apply the plan to accessible destinations and inspect results, including unsuccessful or skipped operations.
7. Save a fresh snapshot and synchronization history for the locations that changed.

## Synchronization modes

| Mode | Behavior |
| --- | --- |
| Update | Copy selected new and changed files from source to destination. |
| Mirror | Match the destination to the source, with explicit review of deletions. |
| Two-way | Compare both sides with their shared baseline and surface independent edits as conflicts. |
| Versioned backup | Preserve prior destination versions before overwriting or deleting. |
| Manual | Select operations and direction individually. |

Manual and update modes are the first execution milestone. Mirror, two-way and versioned backup depend on reliable planning, execution and history.

## Acceptance examples

- Copy a modified document from a working folder to a same-drive backup and a team folder.
- Compare a local folder with the last exported snapshot from another PC even when that PC is offline.
- Detect independently edited versions of the same file when a common baseline is available.
- Distinguish an unavailable root or unreadable file from a genuine deletion.
- Preview a mirror operation and display its deletions before execution.
- Preserve the original destination file when a copy is interrupted.

## User interface

The desktop interface should offer a project and location browser, side-by-side file comparison, filters, snapshot history, a synchronization plan and live operation progress. Large file lists should support virtualization and efficient search. The status of a local cloud-folder operation and the provider's cloud upload status are distinct.

## Scope boundaries

Snapshots contain metadata and hashes. Historical file contents are available only if a versioned backup explicitly preserves them. Snapshots can compare arbitrary binary assets, documents and media at the file level. Semantic document comparison and visual image diffs are possible later extensions.

A backup on the working drive can protect against accidental changes when versioning is enabled. Protection against drive failure depends on a separate storage location.
