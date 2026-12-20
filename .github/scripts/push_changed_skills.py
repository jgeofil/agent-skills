#!/usr/bin/env python3
"""Detect and push changed skills under skills/ to LocalSkills."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ZERO_SHA = "0" * 40
IGNORED_CHANGE_BASENAMES = frozenset({".localskills.json", ".DS_Store", "Thumbs.db"})
IGNORED_PACKAGE_NAMES = frozenset(
    {
        ".localskills.json",
        ".localskills",
        ".DS_Store",
        ".git",
        "node_modules",
        "Thumbs.db",
    }
)
MAX_MESSAGE_LENGTH = 120


@dataclass(frozen=True)
class SkillTarget:
    """Represents a resolved skill to push or publish."""

    skill_dir: Path
    action: Literal["push", "publish"]
    skill_id: str | None
    name: str
    folder: str | None
    is_package: bool


def _run_git(
    repo_root: Path, *args: str, check: bool = True
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=check,
    )


def _commit_exists(repo_root: Path, rev: str) -> bool:
    result = _run_git(repo_root, "cat-file", "-e", f"{rev}^{{commit}}", check=False)
    return result.returncode == 0


def ensure_base_commit(repo_root: Path, before: str | None, after: str) -> str | None:
    """Resolve a usable base commit for diffing up to `after`."""
    cleaned_before = (before or "").strip()
    if cleaned_before and cleaned_before != ZERO_SHA:
        if not _commit_exists(repo_root, cleaned_before):
            _run_git(
                repo_root,
                "fetch",
                "--no-tags",
                "--depth=1",
                "origin",
                cleaned_before,
                check=False,
            )
        if _commit_exists(repo_root, cleaned_before):
            return cleaned_before

    parent = _run_git(
        repo_root, "rev-parse", "--verify", "--quiet", f"{after}~1", check=False
    )
    if parent.returncode == 0 and parent.stdout.strip():
        return f"{after}~1"
    return None


def get_changed_files(
    repo_root: Path,
    skills_root: Path,
    before: str | None,
    after: str,
) -> list[Path]:
    """Return paths under `skills_root` changed between base and `after`."""
    base = ensure_base_commit(repo_root, before, after)
    skills_arg = skills_root.as_posix()
    if base is not None:
        result = _run_git(
            repo_root,
            "diff",
            "--name-only",
            "-z",
            base,
            after,
            "--",
            skills_arg,
        )
    else:
        result = _run_git(
            repo_root,
            "ls-tree",
            "-r",
            "-z",
            "--name-only",
            after,
            "--",
            skills_arg,
        )
    return [Path(entry) for entry in result.stdout.split("\0") if entry]


def resolve_skill_dir_for_file(
    rel_file: Path,
    repo_root: Path,
    skills_root: Path,
) -> Path | None:
    """Map a changed file path to its owning skill directory, if any."""
    if rel_file == skills_root / "README.md":
        return None
    if rel_file.name in IGNORED_CHANGE_BASENAMES:
        return None
    if skills_root not in rel_file.parents:
        return None

    candidates: list[Path] = []
    current = rel_file.parent
    while current != skills_root and skills_root in current.parents:
        candidates.append(current)
        current = current.parent

    # Pass 1: prefer the nearest tracked skill (.localskills.json + SKILL.md)
    # so sub-skills nested inside a tracked parent (e.g. development/openspec)
    # resolve to the parent package rather than being treated as new skills.
    for candidate in candidates:
        abs_dir = repo_root / candidate
        if (abs_dir / ".localskills.json").is_file() and (
            abs_dir / "SKILL.md"
        ).is_file():
            return candidate

    # Pass 2: fall back to the nearest directory with SKILL.md (new untracked skill).
    for candidate in candidates:
        abs_dir = repo_root / candidate
        if (abs_dir / "SKILL.md").is_file():
            return candidate

    return None


def discover_all_skill_dirs(repo_root: Path, skills_root: Path) -> list[Path]:
    """Discover all tracked skills and top-level untracked skills under `skills_root`."""
    abs_root = repo_root / skills_root
    if not abs_root.is_dir():
        return []

    tracked: set[Path] = set()
    skill_md_dirs: set[Path] = set()

    for dirpath, dirnames, filenames in os.walk(abs_root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_PACKAGE_NAMES)
        rel_dir = Path(dirpath).relative_to(repo_root)
        if rel_dir == skills_root:
            continue
        file_set = set(filenames)
        if "SKILL.md" in file_set:
            skill_md_dirs.add(rel_dir)
            if ".localskills.json" in file_set:
                tracked.add(rel_dir)

    untracked = {
        d
        for d in skill_md_dirs
        if d not in tracked and not any(p in tracked for p in d.parents)
    }
    return sorted(tracked | untracked)


def resolve_explicit_skills(
    spec: str,
    repo_root: Path,
    skills_root: Path,
) -> list[Path]:
    """Parse an explicit `--skills` specification (`all` or comma/newline-separated paths)."""
    cleaned = spec.strip()
    if cleaned.lower() == "all":
        return discover_all_skill_dirs(repo_root, skills_root)

    raw_items = [
        item.strip().rstrip("/") for item in cleaned.replace("\n", ",").split(",")
    ]
    resolved: set[Path] = set()
    for item in raw_items:
        if not item:
            continue
        path = Path(item)
        if path != skills_root and skills_root not in path.parents:
            path = skills_root / path
        skill_md = repo_root / path / "SKILL.md"
        if not skill_md.is_file():
            raise ValueError(
                f"Invalid skill path '{item}': missing {path / 'SKILL.md'}"
            )
        resolved.add(path)
    return sorted(resolved)


def parse_frontmatter_name(skill_md: Path) -> str | None:
    """Extract top-level `name` from YAML frontmatter without regex backtracking."""
    try:
        lines = skill_md.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None

    if not lines or lines[0].strip() != "---":
        return None

    for line in lines[1:]:
        if line.strip() == "---":
            break
        if not line.startswith("name:"):
            continue
        raw_value = line.split(":", 1)[1].strip()
        if (
            len(raw_value) >= 2
            and raw_value[0] == raw_value[-1]
            and raw_value[0] in {"'", '"'}
        ):
            raw_value = raw_value[1:-1].strip()
        if not raw_value or raw_value in {">", ">-", "|", "|-"}:
            return None
        return raw_value

    return None


def _iter_package_files(abs_skill_dir: Path) -> list[tuple[Path, Path]]:
    """Yield `(src_abs, rel_path)` for all regular files included in a skill package."""
    files: list[tuple[Path, Path]] = []
    for dirpath, dirnames, filenames in os.walk(abs_skill_dir, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_PACKAGE_NAMES)
        current_dir = Path(dirpath)
        for filename in sorted(filenames):
            if filename in IGNORED_PACKAGE_NAMES:
                continue
            src = current_dir / filename
            try:
                st = src.stat() if src.is_symlink() else src.lstat()
            except OSError:
                # Skip broken symlinks.
                continue
            if not stat.S_ISREG(st.st_mode):
                continue
            files.append((src, src.relative_to(abs_skill_dir)))
    return files


def is_multi_file_skill(abs_skill_dir: Path) -> bool:
    """Return True if the skill directory contains non-ignored files besides root SKILL.md."""
    return any(rel != Path("SKILL.md") for _, rel in _iter_package_files(abs_skill_dir))


def build_skill_target(
    rel_skill_dir: Path,
    repo_root: Path,
    skills_root: Path,
) -> SkillTarget:
    """Build a `SkillTarget` from a skill directory relative to `repo_root`."""
    abs_skill_dir = repo_root / rel_skill_dir
    meta_path = abs_skill_dir / ".localskills.json"

    if meta_path.is_file():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(
                f"Failed to read {rel_skill_dir / '.localskills.json'}: {exc}"
            ) from exc
        if not isinstance(data, dict):
            raise ValueError(
                f"Expected JSON object in {rel_skill_dir / '.localskills.json'}"
            )
        skill_id = data.get("publicId") or data.get("id")
        if not isinstance(skill_id, str) or not skill_id.strip():
            raise ValueError(
                f"Missing non-empty 'publicId' or 'id' in {rel_skill_dir / '.localskills.json'}"
            )
        action: Literal["push", "publish"] = "push"
        resolved_id: str | None = skill_id.strip()
    else:
        action = "publish"
        resolved_id = None

    rel_in_skills = rel_skill_dir.relative_to(skills_root)
    folder = (
        None if rel_in_skills.parent == Path(".") else rel_in_skills.parent.as_posix()
    )
    name = parse_frontmatter_name(abs_skill_dir / "SKILL.md") or rel_skill_dir.name
    is_package = is_multi_file_skill(abs_skill_dir)

    return SkillTarget(
        skill_dir=rel_skill_dir,
        action=action,
        skill_id=resolved_id,
        name=name,
        folder=folder,
        is_package=is_package,
    )


def stage_package_dir(abs_skill_dir: Path, tmp_root: Path) -> Path:
    """Copy a skill package into `tmp_root`, excluding ignored metadata files."""
    dest_root = tmp_root / abs_skill_dir.name
    dest_root.mkdir(parents=True, exist_ok=True)
    for src, rel in _iter_package_files(abs_skill_dir):
        dest = dest_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    return dest_root


def default_commit_message(repo_root: Path, after: str) -> str:
    """Build a short version message from the target commit."""
    result = _run_git(
        repo_root, "show", "-s", "--format=via GitHub %h: %s", after, check=False
    )
    if result.returncode == 0 and result.stdout.strip():
        msg = result.stdout.strip()
    else:
        msg = f"via GitHub {after[:7]}"
    if len(msg) > MAX_MESSAGE_LENGTH:
        return msg[: MAX_MESSAGE_LENGTH - 3].rstrip() + "..."
    return msg


def build_command(
    target: SkillTarget,
    upload_path: Path,
    team: str,
    bump: str,
    visibility: str,
    message: str | None,
) -> list[str]:
    """Construct the `localskills` CLI invocation for a target."""
    if target.action == "push":
        if not target.skill_id:
            raise ValueError(f"Missing skill_id for push target {target.skill_dir}")
        cmd = [
            "localskills",
            "push",
            str(upload_path),
            "--skill",
            target.skill_id,
            f"--{bump}",
        ]
    else:
        cmd = [
            "localskills",
            "publish",
            str(upload_path),
            "--team",
            team,
            "--name",
            target.name,
            "--visibility",
            visibility,
        ]
        if target.folder:
            cmd.extend(["--folder", target.folder, "--parents"])

    if message:
        cmd.extend(["-m", message])
    return cmd


def execute_targets(
    targets: list[SkillTarget],
    repo_root: Path,
    team: str,
    bump: str,
    visibility: str,
    message: str | None,
    dry_run: bool = False,
) -> tuple[list[SkillTarget], list[tuple[SkillTarget, str]]]:
    """Push or publish all resolved targets, continuing past individual failures."""
    succeeded: list[SkillTarget] = []
    failed: list[tuple[SkillTarget, str]] = []

    for target in targets:
        abs_skill_dir = repo_root / target.skill_dir
        try:
            with tempfile.TemporaryDirectory(prefix="localskills-stage-") as tmp:
                if target.is_package:
                    upload_path = stage_package_dir(abs_skill_dir, Path(tmp))
                else:
                    upload_path = abs_skill_dir / "SKILL.md"

                cmd = build_command(
                    target, upload_path, team, bump, visibility, message
                )
                if dry_run:
                    print(f"[dry-run] {target.skill_dir}: {shlex.join(cmd)}")
                    succeeded.append(target)
                    continue

                print(f"::group::{target.action} {target.skill_dir}")
                print(f"Running: {shlex.join(cmd)}")
                try:
                    subprocess.run(cmd, cwd=repo_root, check=True)
                finally:
                    print("::endgroup::")
                succeeded.append(target)
        except (
            subprocess.CalledProcessError,
            FileNotFoundError,
            OSError,
            ValueError,
        ) as exc:
            error_msg = str(exc)
            print(
                f"::error::Failed to {target.action} {target.skill_dir}: {error_msg}",
                file=sys.stderr,
            )
            failed.append((target, error_msg))

    return succeeded, failed


def write_github_output(has_changes: bool, count: int) -> None:
    """Append detection outputs to `$GITHUB_OUTPUT` when running in GitHub Actions."""
    output_path = os.environ.get("GITHUB_OUTPUT")
    if not output_path:
        return
    with open(output_path, "a", encoding="utf-8") as fh:
        fh.write(f"has_changes={'true' if has_changes else 'false'}\n")
        fh.write(f"count={count}\n")


def write_step_summary(
    succeeded: list[SkillTarget],
    failed: list[tuple[SkillTarget, str]],
    dry_run: bool,
) -> None:
    """Append a markdown summary table to `$GITHUB_STEP_SUMMARY` when available."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return

    heading = (
        "LocalSkills Push Summary (dry run)" if dry_run else "LocalSkills Push Summary"
    )
    lines = [
        f"## {heading}",
        "",
        "| Skill | Action | Mode | ID / Folder | Status |",
        "| --- | --- | --- | --- | --- |",
    ]
    for target in succeeded:
        mode = "package" if target.is_package else "file"
        ref = target.skill_id if target.action == "push" else (target.folder or "/")
        lines.append(
            f"| `{target.skill_dir.as_posix()}` | `{target.action}` | {mode} | `{ref}` | OK |"
        )
    for target, error_msg in failed:
        mode = "package" if target.is_package else "file"
        ref = target.skill_id if target.action == "push" else (target.folder or "/")
        clean_err = error_msg.replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| `{target.skill_dir.as_posix()}` | `{target.action}` | {mode} | `{ref}` | FAIL: {clean_err} |"
        )
    lines.append("")

    with open(summary_path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def resolve_targets(
    repo_root: Path,
    skills_root: Path,
    before: str | None,
    after: str,
    skills_spec: str | None,
) -> list[SkillTarget]:
    """Resolve `SkillTarget` list from explicit `--skills` or git diff."""
    if skills_spec and skills_spec.strip():
        skill_dirs = resolve_explicit_skills(skills_spec, repo_root, skills_root)
    else:
        changed_files = get_changed_files(repo_root, skills_root, before, after)
        found: set[Path] = set()
        for rel_file in changed_files:
            skill_dir = resolve_skill_dir_for_file(rel_file, repo_root, skills_root)
            if skill_dir is not None:
                found.add(skill_dir)
        skill_dirs = sorted(found)

    return [
        build_skill_target(skill_dir, repo_root, skills_root)
        for skill_dir in skill_dirs
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Detect and push changed skills under skills/ to LocalSkills."
    )
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--skills-root", type=Path, default=Path("skills"))
    parser.add_argument("--before", default=None)
    parser.add_argument("--after", default="HEAD")
    parser.add_argument("--skills", default=None)
    parser.add_argument("--team", default="jgf")
    parser.add_argument("--bump", choices=("patch", "minor", "major"), default="patch")
    parser.add_argument(
        "--visibility",
        choices=("private", "public", "unlisted"),
        default="private",
    )
    parser.add_argument("--message", default=None)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = args.repo_root.resolve()
    skills_root = args.skills_root

    try:
        targets = resolve_targets(
            repo_root, skills_root, args.before, args.after, args.skills
        )
    except (ValueError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.check:
        write_github_output(has_changes=bool(targets), count=len(targets))
        if not targets:
            print("No changed skills detected.")
            return 0
        print(f"Detected {len(targets)} skill(s):")
        for target in targets:
            mode = "package" if target.is_package else "file"
            ref = target.skill_id if target.action == "push" else (target.folder or "/")
            print(f"  - {target.skill_dir.as_posix()} ({target.action}, {mode}, {ref})")
        return 0

    if not targets:
        print("No changed skills to push.")
        return 0

    message = (
        args.message
        if args.message is not None
        else default_commit_message(repo_root, args.after)
    )
    succeeded, failed = execute_targets(
        targets=targets,
        repo_root=repo_root,
        team=args.team,
        bump=args.bump,
        visibility=args.visibility,
        message=message,
        dry_run=args.dry_run,
    )
    write_step_summary(succeeded, failed, dry_run=args.dry_run)

    print(f"Done: {len(succeeded)} succeeded, {len(failed)} failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
