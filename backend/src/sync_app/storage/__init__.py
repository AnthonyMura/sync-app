from pathlib import Path
import os
import stat

from sync_app.models import Availability, validate_relative_path


def root_availability(root: Path) -> Availability:
    try:
        info = root.stat()
        if not stat.S_ISDIR(info.st_mode):
            return Availability.INACCESSIBLE
        with os.scandir(root) as entries:
            next(entries, None)
        return Availability.AVAILABLE
    except FileNotFoundError:
        return Availability.MISSING
    except OSError:
        return Availability.INACCESSIBLE


def normalize_root(value: str) -> Path:
    root = Path(value)
    if not root.is_absolute():
        raise ValueError("Location requires an absolute directory path")
    try:
        return root.resolve(strict=False)
    except (OSError, RuntimeError) as error:
        raise ValueError(f"Unable to resolve location: {error}") from error


def roots_overlap(first: Path, second: Path) -> bool:
    return first == second or first.is_relative_to(second) or second.is_relative_to(first)


def unsupported_entry(info: os.stat_result) -> bool:
    # Do not follow links or hydrate online-only cloud files during inspection.
    flags = getattr(info, "st_file_attributes", 0)
    unsafe_flags = (
        getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        | getattr(stat, "FILE_ATTRIBUTE_OFFLINE", 0)
        | 0x00400000  # FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
        | 0x00040000  # FILE_ATTRIBUTE_RECALL_ON_OPEN
    )
    return stat.S_ISLNK(info.st_mode) or bool(flags & unsafe_flags)


def resolve_entry(root: Path, relative_path: str) -> Path:
    validate_relative_path(relative_path)
    root = root.resolve(strict=True)
    candidate = root.joinpath(*relative_path.split("/"))
    current = root
    for component in relative_path.split("/"):
        current = current / component
        try:
            attributes = current.lstat()
        except FileNotFoundError:
            continue
        if unsupported_entry(attributes):
            raise ValueError(f"Unsupported link or reparse point: {current}")
    if not candidate.resolve(strict=False).is_relative_to(root):
        raise ValueError("Entry escapes location root")
    return candidate
