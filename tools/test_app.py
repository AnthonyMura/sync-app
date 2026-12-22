"""Run the Sync App test suites from any working directory."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def run(label: str, command: list[str], cwd: Path) -> None:
    print(f"\n{label}", flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-only", action="store_true", help="Skip Electron and its desktop runtime")
    args = parser.parse_args()
    python = ROOT / "backend" / ".venv" / (
        "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    )
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    if not python.is_file():
        parser.error("Backend dependencies are missing. Run uv sync --project backend first.")
    if not args.backend_only and not npm:
        parser.error("npm is required for the desktop test.")

    try:
        run("Backend tests", [str(python), "-m", "pytest", "-q"], ROOT / "backend")
        run("Documentation checks", [sys.executable, "tools/check_docs.py"], ROOT)
        if not args.backend_only:
            run("Desktop build and end-to-end test", [npm, "run", "test:smoke"], ROOT / "desktop")
    except subprocess.CalledProcessError as error:
        return error.returncode or 1
    print("\nAll selected checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
