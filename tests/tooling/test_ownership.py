"""Exercise the real index, local hook and pull-request diff in disposable repositories."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts/check_ownership.py"
pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="Git required for host checks")


def run(repo, *args, env=None):
    return subprocess.run(
        args, cwd=repo, env=env, text=True, capture_output=True, timeout=20, check=False
    )


def git(repo, *args):
    result = run(repo, "git", *args)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def stage(repo, name, content="new"):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    git(repo, "add", "--", name)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    # Isolate this fixture from the user's actual index, signing and hook settings.
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git(tmp_path, "init", "-q", "-b", "dev")
    git(tmp_path, "config", "user.name", "Test Contributor")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    stage(tmp_path, "config/ownership.json", (ROOT / "config/ownership.json").read_text())
    stage(tmp_path, "src/distributedfs/consensus/peer.py")
    stage(tmp_path, "tests/storage/test_file.py")
    git(tmp_path, "commit", "-qm", "fixture")
    return tmp_path


@pytest.mark.parametrize(
    "member,area", list(enumerate(("ordering", "consensus", "lifecycle", "replication"), 1))
)
def test_own_suite_and_records(repo, member, area):
    git(repo, "switch", "-c", f"member{member}")
    stage(repo, f"tests/integration/{area}/file with spaces.py")
    stage(repo, f"docs/development/member{member}/PROGRESS.md")
    result = run(repo, sys.executable, CHECKER, "--member", str(member))
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("branch", ["dev", "main", "docs/planning", "member5", "unknown"])
def test_reject_wrong_branch(repo, branch):
    if branch != "dev":
        git(repo, "switch", "-c", branch)
    stage(repo, "tests/ordering/test_clock.py")
    result = run(repo, sys.executable, CHECKER)
    assert result.returncode == 1 and "No direct changes" in result.stderr


def test_expected_member_and_empty_index(repo):
    git(repo, "switch", "-c", "member2")
    assert "Expected member1" in run(repo, sys.executable, CHECKER, "--member", "1").stderr
    assert "No changes" in run(repo, sys.executable, CHECKER).stderr


def test_unowned_rename_delete_and_prefix(repo):
    git(repo, "switch", "-c", "member1")
    git(repo, "rm", "tests/storage/test_file.py")
    stage(repo, "tests/ordering-sibling/other.py")
    stage(repo, "tests/ordering/valid.py")
    git(repo, "mv", "src/distributedfs/consensus/peer.py", "tests/ordering/moved.py")
    result = run(repo, sys.executable, CHECKER)
    assert result.returncode == 1
    for path in ("consensus/peer.py", "tests/storage", "ordering-sibling"):
        assert path in result.stderr
    assert "valid.py" not in result.stderr


def pr(repo, source, target="dev", remote="team/project"):
    env = dict(os.environ)
    env.update(
        SOURCE_REPO=remote, GITHUB_REPOSITORY="team/project",
        GITHUB_HEAD_REF=source, GITHUB_BASE_REF=target,
        BASE_SHA=git(repo, "rev-parse", "dev"), HEAD_SHA=git(repo, "rev-parse", "HEAD"),
    )
    return run(repo, sys.executable, CHECKER, "--pr", env=env)


def test_policy_cannot_grant_itself_access(repo):
    git(repo, "switch", "-c", "member3")
    policy = json.loads((repo / "config/ownership.json").read_text())
    policy["shared"].remove("config/ownership.json")
    policy["member3"].extend(["config/ownership.json", "other/"])
    stage(repo, "config/ownership.json", json.dumps(policy))
    stage(repo, "other/file.py")
    assert "other/file.py" in run(repo, sys.executable, CHECKER).stderr
    git(repo, "commit", "-qm", "test incoming policy")
    result = pr(repo, "member3")
    assert result.returncode == 1 and "config/ownership.json" in result.stderr


def test_pull_request_routing_and_divergence(repo):
    git(repo, "switch", "-c", "member4")
    stage(repo, "tests/storage/added.py")
    git(repo, "commit", "-qm", "member work")
    git(repo, "switch", "dev")
    stage(repo, "tests/client/unrelated.py")
    git(repo, "commit", "-qm", "new target work")
    git(repo, "switch", "member4")
    assert pr(repo, "member4").returncode == 0
    assert pr(repo, "member1").returncode == 1
    assert pr(repo, "member4", "main").returncode == 1
    assert pr(repo, "dev", "main").returncode == 0
    assert pr(repo, "dev", "main", "fork/project").returncode == 1


def test_shared_change_is_scoped(repo):
    git(repo, "switch", "-c", "shared/cr-001")
    stage(repo, "docs/contract-changes/CR-001.md")
    assert run(repo, sys.executable, CHECKER).returncode == 0
    stage(repo, "src/distributedfs/metadata/other.py")
    assert run(repo, sys.executable, CHECKER).returncode == 1


def test_opt_in_hook_blocks_cross_owner_commit(repo, monkeypatch):
    git(repo, "switch", "-c", "member1")
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
    stage(repo, "scripts/check_ownership.py", CHECKER.read_text(encoding="utf-8"))
    hook = repo / ".githooks/pre-commit"
    stage(repo, ".githooks/pre-commit", (ROOT / ".githooks/pre-commit").read_text())
    hook.chmod(0o755)
    git(repo, "commit", "-qm", "hook fixtures")
    git(repo, "config", "core.hooksPath", ".githooks")
    stage(repo, "tests/ordering/allowed.py")
    git(repo, "commit", "-qm", "valid")
    stage(repo, "tests/consensus/forbidden.py")
    result = run(repo, "git", "commit", "-qm", "blocked")
    assert result.returncode != 0 and "forbidden.py" in result.stderr
    assert git(repo, "log", "-1", "--format=%s") == "valid"
