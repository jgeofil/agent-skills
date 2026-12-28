"""Hermetic unit tests for skills/codebase-architecture/scripts/scan.py."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "skills" / "codebase-architecture" / "scripts" / "scan.py"


def _load_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("codebase_scan", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


scan = _load_module()


def test_is_git_repo_detects_non_git_and_git_dirs(tmp_path: Path) -> None:
    assert scan.is_git_repo(tmp_path) is False
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    assert scan.is_git_repo(tmp_path) is True


def test_find_entry_points_expands_globs_and_deduplicates(tmp_path: Path) -> None:
    api_dir = tmp_path / "cmd" / "api"
    api_dir.mkdir(parents=True)
    (api_dir / "main.go").write_text("package main\n", encoding="utf-8")
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "main.py").write_text("print('hi')\n", encoding="utf-8")

    entries = scan.find_entry_points(tmp_path)
    assert entries == ["cmd/api/main.go", "src/main.py"]


def test_detect_containers_expands_globs_without_k8s_duplication(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile.prod").write_text("FROM python:3.12\n", encoding="utf-8")
    (tmp_path / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
    k8s_dir = tmp_path / "k8s"
    k8s_dir.mkdir()
    (k8s_dir / "deploy.yaml").write_text("kind: Deployment\n", encoding="utf-8")

    containers = scan.detect_containers(tmp_path)
    assert "Container: Docker (Dockerfile.prod) found" in containers
    assert "Orchestration: Docker Compose found" in containers
    k8s_entries = [entry for entry in containers if "Kubernetes" in entry or "k8s" in entry]
    assert k8s_entries == ["Orchestration: Kubernetes configs found"]


def test_detect_performance_markers_handles_dirs_and_prof_globs(tmp_path: Path) -> None:
    (tmp_path / "benchmark").mkdir()
    (tmp_path / "app.prof").write_bytes(b"prof")

    markers = scan.detect_performance_markers(tmp_path)
    assert "Performance: benchmark/ directory found" in markers
    assert "Performance: app.prof found" in markers


def test_search_todos_uses_word_boundaries_excludes_tests_and_json_and_limits(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "app.py").write_text(
        "AUTODOC = 1\nMETHODS = 2\n# TODO FIXME combined once\n",
        encoding="utf-8",
    )
    (src / "data.json").write_text('{"note": "TODO ignore me"}\n', encoding="utf-8")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_x.py").write_text("# TODO ignore test\n", encoding="utf-8")

    todos = scan.search_todos(tmp_path)
    assert todos == ["src/app.py:3: # TODO FIXME combined once"]

    (src / "many.py").write_text("".join(f"# TODO item {i}\n" for i in range(scan.TODO_LIMIT + 10)), encoding="utf-8")
    assert len(scan.search_todos(tmp_path)) == scan.TODO_LIMIT


def test_read_file_preview_handles_empty_and_truncated_files(tmp_path: Path) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")
    assert scan.read_file_preview(empty, max_lines=3) == "[Empty file]"

    large = tmp_path / "large.txt"
    large.write_text("\n".join(f"line {i}" for i in range(10)) + "\n", encoding="utf-8")
    preview = scan.read_file_preview(large, max_lines=3)
    assert "line 0" in preview
    assert "line 2" in preview
    assert "line 3" not in preview
    assert "[TRUNCATED] Showing first 3 lines." in preview


def test_main_writes_report_to_output_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
    out_file = tmp_path / "out" / "report.txt"
    monkeypatch.chdir(tmp_path)

    rc = scan.main(["--output", str(out_file)])
    assert rc == 0
    content = out_file.read_text(encoding="utf-8")
    assert "=== STACK DETECTION (manifest files) ===" in content
    assert "Not a git repository" in content
    assert "=== SCAN COMPLETE ===" in content
