"""Audit workspace documentation, role boundaries and the preserved assignment."""

import hashlib
import re
from pathlib import Path

from check_ownership import MEMBERS, POLICY, load_policy

ROOT = Path(__file__).resolve().parents[1]
PDF_HASH = "d191480f5ed377a9e0e929c96568d0963802b14df1abde5af463c4008fe21ab2"


def check_links(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    links = 0
    for target in re.findall(r"\]\(([^)]+)\)", text):
        if "://" in target:
            continue
        name, _, anchor = target.partition("#")
        dest = (path.parent / name).resolve() if name else path
        if not dest.is_relative_to(ROOT) or not dest.is_file():
            raise ValueError(f"{path.name} has a broken link to {target}")
        if anchor:
            headings = re.findall(r"^#+ (.+)$", dest.read_text(encoding="utf-8"), re.M)
            if anchor not in [re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-") for h in headings]:
                raise ValueError(f"Missing heading in {target}")
        links += 1
    return links


def main() -> None:
    pdf = ROOT / "docs/assignment/SCS2314_Group_Assignment.pdf"
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_HASH:
        raise ValueError("Original assignment copy changed")
    policy = load_policy((ROOT / POLICY).read_bytes())
    phases = None
    for n, branch in enumerate(MEMBERS, 1):
        prompt = (ROOT / f"docs/agent-prompts/MEMBER_{n}_PROMPT.md").read_text(encoding="utf-8")
        guide = (ROOT / f"docs/roles/MEMBER_{n}.md").read_text(encoding="utf-8")
        steps = re.findall(r"^## .*", prompt, re.M)
        if len(steps) != 5 or (phases and steps != phases):
            raise ValueError(f"Inconsistent prompt phases for {branch}")
        phases = steps
        required = re.findall(r"^- `([^`]+)`$", prompt, re.M)
        records = {f"docs/development/{branch}/{name}.md" for name in ("PLAN", "PROGRESS", "VIVA_NOTES")}
        if not records.issubset(required) or "AGENTS.md" not in required:
            raise ValueError(f"Missing instructions or records for {branch}")
        for path in required + policy[branch]:
            if not (ROOT / path).exists():
                raise ValueError(f"{branch} refers to a missing path: {path}")
        line = next(s for s in prompt.splitlines() if s.startswith("Your complete write allowlist"))
        allowed = guide.split("## Exact write boundary\n\n")[1].split("\n")[0]
        for section in (line, allowed):
            if sorted(re.findall(r"`([^`]+)`", section)) != sorted(policy[branch]):
                raise ValueError(f"Ownership mismatch for {branch}")
        if f"origin/{branch}?" not in prompt or "origin/dev" not in guide:
            raise ValueError(f"Branch instructions inconsistent for {branch}")
    docs = [ROOT / "README.md", ROOT / "AGENTS.md", *(ROOT / "docs").rglob("*.md")]
    count = sum(check_links(path) for path in docs)
    print(f"Checked four roles, assignment digest and {count} local links in {len(docs)} documents")


if __name__ == "__main__":
    main()
