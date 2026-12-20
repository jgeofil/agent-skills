"""Unit tests for .github/scripts/push_changed_skills.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import pytest

SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / ".github"
    / "scripts"
    / "push_changed_skills.py"
)


def _load_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("push_changed_skills", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


pcs = _load_module()


@pytest.fixture(autouse=True)
def _clear_github_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def _write_skill(
    root: Path,
    rel_dir: str,
    *,
    skill_md: str = "---\nname: test-skill\ndescription: demo\n---\nBody\n",
    meta: dict[str, object] | None = None,
    extra_files: dict[str, str] | None = None,
) -> Path:
    skill_dir = root / rel_dir
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    if meta is not None:
        (skill_dir / ".localskills.json").write_text(json.dumps(meta), encoding="utf-8")
    for rel_file, content in (extra_files or {}).items():
        target = skill_dir / rel_file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return skill_dir


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def test_single_file_tracked_skill_push(tmp_path: Path) -> None:
    _write_skill(
        tmp_path, "skills/automate", meta={"publicId": "pub123", "id": "uuid-1"}
    )
    rel_file = Path("skills/automate/SKILL.md")

    skill_dir = pcs.resolve_skill_dir_for_file(rel_file, tmp_path, Path("skills"))
    assert skill_dir == Path("skills/automate")

    target = pcs.build_skill_target(skill_dir, tmp_path, Path("skills"))
    assert target.action == "push"
    assert target.skill_id == "pub123"
    assert target.is_package is False

    cmd = pcs.build_command(
        target,
        tmp_path / target.skill_dir / "SKILL.md",
        team="jgf",
        bump="patch",
        visibility="private",
        message="via GitHub abc1234",
    )
    assert cmd == [
        "localskills",
        "push",
        str(tmp_path / "skills/automate/SKILL.md"),
        "--skill",
        "pub123",
        "--patch",
        "-m",
        "via GitHub abc1234",
    ]


def test_multi_file_tracked_skill_staged_without_metadata(tmp_path: Path) -> None:
    skill_dir = _write_skill(
        tmp_path,
        "skills/audio-visual/demo",
        meta={"id": "uuid-only-1"},
        extra_files={
            "references/guide.md": "hello",
            "node_modules/pkg/index.js": "ignored",
            ".DS_Store": "ignored",
        },
    )

    resolved = pcs.resolve_skill_dir_for_file(
        Path("skills/audio-visual/demo/references/deleted.md"),
        tmp_path,
        Path("skills"),
    )
    assert resolved == Path("skills/audio-visual/demo")

    target = pcs.build_skill_target(resolved, tmp_path, Path("skills"))
    assert target.action == "push"
    assert target.skill_id == "uuid-only-1"
    assert target.is_package is True

    stage_root = tmp_path / "staged"
    staged = pcs.stage_package_dir(skill_dir, stage_root)
    assert (staged / "SKILL.md").is_file()
    assert (staged / "references" / "guide.md").is_file()
    assert not (staged / ".localskills.json").exists()
    assert not (staged / "node_modules").exists()
    assert not (staged / ".DS_Store").exists()


def test_deeply_nested_tracked_skill_resolved(tmp_path: Path) -> None:
    _write_skill(
        tmp_path,
        "skills/development/egm/skills/egm-bootstrap",
        meta={"publicId": "egmPub"},
    )
    resolved = pcs.resolve_skill_dir_for_file(
        Path("skills/development/egm/skills/egm-bootstrap/SKILL.md"),
        tmp_path,
        Path("skills"),
    )
    assert resolved == Path("skills/development/egm/skills/egm-bootstrap")
    target = pcs.build_skill_target(resolved, tmp_path, Path("skills"))
    assert target.action == "push"
    assert target.skill_id == "egmPub"


def test_nested_skill_md_under_tracked_parent_resolves_to_parent(
    tmp_path: Path,
) -> None:
    _write_skill(
        tmp_path,
        "skills/development/openspec",
        meta={"publicId": "osParent"},
        extra_files={"openspec-apply-change/SKILL.md": "---\nname: apply\n---\nSub\n"},
    )

    resolved = pcs.resolve_skill_dir_for_file(
        Path("skills/development/openspec/openspec-apply-change/SKILL.md"),
        tmp_path,
        Path("skills"),
    )
    assert resolved == Path("skills/development/openspec")

    discovered = pcs.discover_all_skill_dirs(tmp_path, Path("skills"))
    assert discovered == [Path("skills/development/openspec")]


def test_new_untracked_top_level_skill_publish(tmp_path: Path) -> None:
    _write_skill(
        tmp_path,
        "skills/new-skill",
        skill_md='---\nname: "My New Skill"\ndescription: test\n---\nBody\n',
        meta=None,
    )

    resolved = pcs.resolve_skill_dir_for_file(
        Path("skills/new-skill/SKILL.md"),
        tmp_path,
        Path("skills"),
    )
    assert resolved == Path("skills/new-skill")

    target = pcs.build_skill_target(resolved, tmp_path, Path("skills"))
    assert target.action == "publish"
    assert target.skill_id is None
    assert target.name == "My New Skill"
    assert target.folder is None
    assert target.is_package is False

    cmd = pcs.build_command(
        target,
        tmp_path / target.skill_dir / "SKILL.md",
        team="jgf",
        bump="patch",
        visibility="private",
        message=None,
    )
    assert cmd == [
        "localskills",
        "publish",
        str(tmp_path / "skills/new-skill/SKILL.md"),
        "--team",
        "jgf",
        "--name",
        "My New Skill",
        "--visibility",
        "private",
    ]


def test_new_untracked_nested_multi_file_skill_publish(tmp_path: Path) -> None:
    skill_dir = _write_skill(
        tmp_path,
        "skills/audio-visual/new-tool",
        skill_md="---\nname: new-tool\n---\nBody\n",
        meta=None,
        extra_files={"scripts/run.py": "print('hi')\n"},
    )

    resolved = pcs.resolve_skill_dir_for_file(
        Path("skills/audio-visual/new-tool/scripts/run.py"),
        tmp_path,
        Path("skills"),
    )
    assert resolved == Path("skills/audio-visual/new-tool")

    target = pcs.build_skill_target(resolved, tmp_path, Path("skills"))
    assert target.action == "publish"
    assert target.folder == "audio-visual"
    assert target.is_package is True

    staged = pcs.stage_package_dir(skill_dir, tmp_path / "stage")
    assert (staged / "SKILL.md").is_file()
    assert (staged / "scripts" / "run.py").is_file()
    assert not (staged / ".localskills.json").exists()

    cmd = pcs.build_command(
        target,
        staged,
        team="jgf",
        bump="minor",
        visibility="private",
        message="init",
    )
    assert cmd == [
        "localskills",
        "publish",
        str(staged),
        "--team",
        "jgf",
        "--name",
        "new-tool",
        "--visibility",
        "private",
        "--folder",
        "audio-visual",
        "--parents",
        "-m",
        "init",
    ]


def test_ignored_files_produce_no_changes_and_github_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_skill(tmp_path, "skills/foo", meta={"publicId": "foo1"})
    (tmp_path / "skills" / "README.md").write_text("# Skills\n", encoding="utf-8")

    for ignored in (
        Path("skills/README.md"),
        Path("skills/foo/.localskills.json"),
        Path("skills/foo/.DS_Store"),
    ):
        assert pcs.resolve_skill_dir_for_file(ignored, tmp_path, Path("skills")) is None

    output_file = tmp_path / "github_output.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output_file))

    with patch.object(
        pcs, "get_changed_files", return_value=[Path("skills/README.md")]
    ):
        rc = pcs.main(["--repo-root", str(tmp_path), "--check"])

    assert rc == 0
    assert output_file.read_text(encoding="utf-8") == "has_changes=false\ncount=0\n"


def test_deleted_skill_directory_is_skipped(tmp_path: Path) -> None:
    (tmp_path / "skills").mkdir()
    assert (
        pcs.resolve_skill_dir_for_file(
            Path("skills/deleted-skill/SKILL.md"),
            tmp_path,
            Path("skills"),
        )
        is None
    )


def test_git_diff_range_detects_multiple_skills_including_spaces(
    tmp_path: Path,
) -> None:
    _git(tmp_path, "init", "-b", "main")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test User")

    _write_skill(tmp_path, "skills/alpha", meta={"publicId": "a1"})
    _write_skill(
        tmp_path,
        "skills/group/beta",
        meta={"publicId": "b1"},
        extra_files={"notes with spaces.md": "v1\n"},
    )
    _write_skill(tmp_path, "skills/gamma", meta={"publicId": "c1"})
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "initial")
    before_sha = _git(tmp_path, "rev-parse", "HEAD")

    (tmp_path / "skills/alpha/SKILL.md").write_text(
        "---\nname: alpha\n---\nv2\n", encoding="utf-8"
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "update alpha")

    (tmp_path / "skills/group/beta/notes with spaces.md").write_text(
        "v2\n", encoding="utf-8"
    )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "update beta")
    after_sha = _git(tmp_path, "rev-parse", "HEAD")

    changed = pcs.get_changed_files(tmp_path, Path("skills"), before_sha, after_sha)
    assert Path("skills/alpha/SKILL.md") in changed
    assert Path("skills/group/beta/notes with spaces.md") in changed

    targets = pcs.resolve_targets(tmp_path, Path("skills"), before_sha, after_sha, None)
    assert [t.skill_dir for t in targets] == [
        Path("skills/alpha"),
        Path("skills/group/beta"),
    ]


def test_explicit_skills_parsing_and_validation(tmp_path: Path) -> None:
    _write_skill(tmp_path, "skills/automate", meta={"publicId": "auto1"})
    _write_skill(tmp_path, "skills/writing/a", meta={"publicId": "wr1"})

    resolved = pcs.resolve_explicit_skills(
        "automate, skills/writing/a/", tmp_path, Path("skills")
    )
    assert resolved == [Path("skills/automate"), Path("skills/writing/a")]

    all_dirs = pcs.resolve_explicit_skills("ALL", tmp_path, Path("skills"))
    assert all_dirs == [Path("skills/automate"), Path("skills/writing/a")]

    with pytest.raises(ValueError, match="missing skills/nonexistent/SKILL.md"):
        pcs.resolve_explicit_skills("nonexistent", tmp_path, Path("skills"))


def test_partial_failure_continues_and_returns_nonzero(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_skill(tmp_path, "skills/first", meta={"publicId": "id1"})
    _write_skill(tmp_path, "skills/second", meta={"publicId": "id2"})

    summary_file = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_file))

    calls: list[list[str]] = []

    def fake_run(
        cmd: list[str], cwd: Path, check: bool
    ) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if "id1" in cmd:
            raise subprocess.CalledProcessError(1, cmd)
        return subprocess.CompletedProcess(cmd, 0)

    with patch.object(pcs.subprocess, "run", side_effect=fake_run):
        rc = pcs.main(
            [
                "--repo-root",
                str(tmp_path),
                "--skills",
                "first,second",
                "--message",
                "test run",
            ]
        )

    assert rc == 1
    assert len(calls) == 2
    assert any("id1" in c for c in calls)
    assert any("id2" in c for c in calls)
    summary = summary_file.read_text(encoding="utf-8")
    assert "FAIL:" in summary
    assert "| OK |" in summary
