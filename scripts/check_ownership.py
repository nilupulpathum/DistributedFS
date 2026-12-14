"""Check the local index or a PR against the committed target policy. Run at repo root."""

import argparse
import json
import os
import re
import subprocess
import sys

POLICY = "config/ownership.json"
MEMBERS = tuple(f"member{i}" for i in range(1, 5))


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def matches(path: str, rule: str) -> bool:
    return path.startswith(rule) if rule.endswith("/") else path == rule


def load_policy(data: bytes) -> dict[str, list[str]]:
    policy = json.loads(data)
    if not isinstance(policy, dict) or set(policy) != {*MEMBERS, "shared"}:
        raise ValueError("Expected four member lists and one shared list")
    seen = []
    for owner, rules in policy.items():
        if not isinstance(rules, list) or not rules:
            raise ValueError(f"Empty or invalid list for {owner}")
        for rule in rules:
            if not isinstance(rule, str) or "\\" in rule or any(
                part in {"", ".", ".."} for part in rule.removesuffix("/").split("/")
            ):
                raise ValueError(f"Invalid rule {rule!r}")
            if any(matches(rule, other) or matches(other, rule) for other in seen):
                raise ValueError(f"Overlapping rule {rule!r}")
            seen.append(rule)
    if POLICY not in policy["shared"]:
        raise ValueError("Policy must remain a shared file")
    return policy


def owner_for(branch: str) -> str:
    if branch in MEMBERS:
        return branch
    if re.fullmatch(r"shared/[a-zA-Z0-9][a-zA-Z0-9._-]*", branch):
        return "shared"
    raise ValueError(f"No direct changes allowed on {branch or 'detached HEAD'}")


def changed_paths(*revisions: str) -> list[str]:
    # Disabling rename detection reports both the old and new path, even across owners.
    raw = git("diff", "--name-only", "--no-renames", "-z", *revisions, "--")
    return [item.decode("utf-8") for item in raw.split(b"\0") if item]


def check(branch: str, base: str, paths: list[str]) -> None:
    owner = owner_for(branch)
    rules = load_policy(git("show", f"{base}:{POLICY}"))[owner]
    if not paths:
        raise ValueError("No changes to validate")
    violations = [path for path in paths if not any(matches(path, rule) for rule in rules)]
    if violations:
        raise ValueError(f"{branch} cannot change {violations!r}")
    print(f"Ownership passed for {branch} ({len(paths)} paths)")


def check_pr() -> None:
    env = os.environ
    if not env["SOURCE_REPO"] or env["SOURCE_REPO"] != env["GITHUB_REPOSITORY"]:
        raise ValueError("Use a branch in the team repository")
    source, target = env["GITHUB_HEAD_REF"], env["GITHUB_BASE_REF"]
    if (source, target) == ("dev", "main"):
        print("Reviewed promotion route dev -> main. Human release approval required.")
        return
    if target != "dev":
        raise ValueError("Only dev may target main. Submit member work to dev.")
    base, head = env["BASE_SHA"], env["HEAD_SHA"]
    if not all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (base, head)):
        raise ValueError("Expected full GitHub commit hashes")
    check(source, base, changed_paths(f"{base}...{head}"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--member", choices="1234", help="Expected member number")
    group.add_argument("--pr", action="store_true", help="Use GitHub PR environment")
    args = parser.parse_args()
    try:
        if args.pr:
            check_pr()
        else:
            branch = git("branch", "--show-current").decode().strip()
            if args.member and branch != f"member{args.member}":
                raise ValueError(f"Expected member{args.member}, found {branch!r}")
            check(branch, "HEAD", changed_paths("--cached"))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(f"Ownership check failed — {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
