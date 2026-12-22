'''Validate the project documentation, module routing and handoff logs.'''

from datetime import datetime
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
errors = []
ENTRY = re.compile(r"^## (\S+) - (.+)$", re.MULTILINE)
LINK = re.compile(r"\[[^\]\n]+\]\(([^)\n]+)\)")
REQUIRED_FIELDS = ("Actions", "Changes", "Decisions", "Verification", "Blockers", "Next")


def require(condition, message):
    if not condition:
        errors.append(message)


def check_log(path):
    if not path.is_file():
        errors.append(f"Missing log: {path.relative_to(ROOT)}")
        return
    content = path.read_text(encoding="utf-8")
    headings = list(ENTRY.finditer(content))
    require(bool(headings), f"{path.name}: no dated work entries")
    require(len(headings) == len(re.findall(r"^## ", content, re.MULTILINE)),
            f"{path.name}: malformed work entry heading")
    for index, heading in enumerate(headings):
        try:
            timestamp = datetime.fromisoformat(heading.group(1))
            require(timestamp.utcoffset() is not None, f"{path.name}: timezone required")
        except ValueError:
            errors.append(f"{path.name}: invalid timestamp {heading.group(1)}")
        end = headings[index + 1].start() if index + 1 < len(headings) else len(content)
        body = content[heading.end():end]
        for field in REQUIRED_FIELDS:
            require(bool(re.search(rf"^- {field}: .+\S", body, re.MULTILINE)),
                    f"{path.name}: entry {heading.group(1)} missing {field}")


def main():
    router = ROOT / "AGENTS.md"
    index = ROOT / "docs/modules.md"
    registry = ROOT / "skills/README.md"
    scope = [router, ROOT / "README.md", ROOT / "LOG.md", ROOT / "backlog/README.md",
             index, ROOT / "docs/product.md", ROOT / "docs/architecture.md", registry]
    for path in scope:
        require(path.is_file(), f"Missing required file: {path.relative_to(ROOT)}")
    if errors:
        return report()

    require(len(router.read_text(encoding="utf-8").splitlines()) <= 40,
            "AGENTS.md exceeds 40 lines")
    modules = {p.stem for p in (ROOT / "docs/modules").glob("*.md")}
    logs = {p.stem for p in (ROOT / "logs").glob("*.md")}
    index_content = index.read_text(encoding="utf-8")
    registered_specs = set(re.findall(r"\]\(modules/([\w-]+)\.md\)", index_content))
    registered_logs = set(re.findall(r"\]\(\.\./logs/([\w-]+)\.md\)", index_content))
    require(bool(modules), "No module contracts found")
    require(modules == logs == registered_specs == registered_logs,
            f"Module contract/log/index mismatch: contracts={modules}, logs={logs}, "
            f"indexed contracts={registered_specs}, indexed logs={registered_logs}")
    skills = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")}
    registered_skills = set(re.findall(r"\]\(([\w-]+)/SKILL\.md\)",
                                       registry.read_text(encoding="utf-8")))
    require(skills == registered_skills, "Skill registry does not match skill files")
    for skill in skills:
        content = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        require(content.startswith(f"---\nname: {skill}\ndescription: "), f"Invalid skill frontmatter: {skill}")

    documents = set(scope)
    for folder in ("docs", "logs", "skills", "backlog"):
        documents.update((ROOT / folder).rglob("*.md"))
    for path in sorted(documents):
        content = path.read_text(encoding="utf-8")
        for target in LINK.findall(content):
            if "://" in target or target.startswith("#"):
                continue
            destination = target.split("#", 1)[0].strip("<>")
            require((path.parent / destination).exists(),
                    f"{path.relative_to(ROOT)}: broken link {target}")
        require(content.endswith("\n") and not content.endswith("\n\n"),
                f"{path.relative_to(ROOT)}: expected one final newline")
        require(all(line == line.rstrip() for line in content.splitlines()),
                f"{path.relative_to(ROOT)}: trailing whitespace")
    check_log(ROOT / "LOG.md")
    for module in sorted(modules):
        check_log(ROOT / "logs" / f"{module}.md")
    return report(len(modules))


def report(module_count=0):
    if errors:
        print("\n".join(f"ERROR: {error}" for error in errors))
        return 1
    print(f"Documentation checks passed ({module_count} module contracts and logs).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
