#!/usr/bin/env python3
"""
scan.py — Collect project discovery information for the acquire-codebase-knowledge skill.
Run from the project root directory.

Usage: python3 scan.py [OPTIONS]

Options:
  --output FILE   Write output to FILE instead of stdout
  --help          Show this message and exit

Exit codes:
  0  Success
  1  Usage or I/O error
"""

from __future__ import annotations

import argparse
import contextlib
import itertools
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import TextIO

TREE_LIMIT = 200
TREE_MAX_DEPTH = 3
TODO_LIMIT = 60
MANIFEST_PREVIEW_LINES = 80
RECENT_COMMITS_LIMIT = 20
CHURN_LIMIT = 20

TODO_RE = re.compile(r"\b(?:TODO|FIXME|HACK)\b")

EXCLUDE_DIRS = frozenset(
    {
        "node_modules",
        ".git",
        "dist",
        "build",
        "out",
        ".next",
        ".nuxt",
        "__pycache__",
        ".venv",
        "venv",
        ".tox",
        "target",
        "vendor",
        "coverage",
        ".nyc_output",
        "generated",
        ".cache",
        ".turbo",
        ".yarn",
        ".pnp",
        "bin",
        "obj",
    }
)

TEST_EXCLUDE_DIRS = EXCLUDE_DIRS | frozenset(
    {
        "test",
        "tests",
        "__tests__",
        "spec",
        "__mocks__",
        "fixtures",
    }
)

MANIFESTS = (
    # JavaScript/Node.js
    "package.json",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lockb",
    "deno.json",
    "deno.jsonc",
    # Python
    "requirements.txt",
    "Pipfile",
    "Pipfile.lock",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "poetry.lock",
    "pdm.lock",
    "uv.lock",
    # Go
    "go.mod",
    "go.sum",
    # Rust
    "Cargo.toml",
    "Cargo.lock",
    # Java/Kotlin
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "settings.gradle",
    "settings.gradle.kts",
    "gradle.properties",
    # PHP/Composer
    "composer.json",
    "composer.lock",
    # Ruby
    "Gemfile",
    "Gemfile.lock",
    "*.gemspec",
    # Elixir
    "mix.exs",
    "mix.lock",
    # Dart/Flutter
    "pubspec.yaml",
    "pubspec.lock",
    # .NET/C#
    "*.csproj",
    "*.sln",
    "*.slnx",
    "global.json",
    "packages.config",
    # Swift
    "Package.swift",
    "Package.resolved",
    # Scala
    "build.sbt",
    "scala-cli.yml",
    # Haskell
    "*.cabal",
    "stack.yaml",
    "cabal.project",
    "cabal.project.local",
    # OCaml
    "dune-project",
    "opam",
    "opam.lock",
    # Nim
    "*.nimble",
    "nim.cfg",
    # Crystal
    "shard.yml",
    "shard.lock",
    # R
    "DESCRIPTION",
    "renv.lock",
    # Julia
    "Project.toml",
    "Manifest.toml",
    # Build systems
    "CMakeLists.txt",
    "Makefile",
    "GNUmakefile",
    "SConstruct",
    "build.xml",
    "BUILD",
    "BUILD.bazel",
    "WORKSPACE",
    "bazel.lock",
    "justfile",
    ".justfile",
    "Taskfile.yml",
    "tox.ini",
    "Vagrantfile",
)

ENTRY_CANDIDATES = (
    # JavaScript/Node.js/TypeScript
    "src/index.ts",
    "src/index.js",
    "src/index.mjs",
    "src/main.ts",
    "src/main.js",
    "src/app.ts",
    "src/app.js",
    "src/server.ts",
    "src/server.js",
    "index.ts",
    "index.js",
    "app.ts",
    "app.js",
    "lib/index.ts",
    "lib/index.js",
    # Go
    "main.go",
    "cmd/main.go",
    "cmd/*/main.go",
    # Python
    "main.py",
    "app.py",
    "server.py",
    "run.py",
    "cli.py",
    "src/main.py",
    "src/__main__.py",
    # .NET/C#
    "Program.cs",
    "src/Program.cs",
    "Main.cs",
    # Java
    "Main.java",
    "Application.java",
    "App.java",
    "src/main/java/Main.java",
    # Kotlin
    "Main.kt",
    "Application.kt",
    "App.kt",
    # Rust
    "src/main.rs",
    "src/lib.rs",
    # Swift
    "main.swift",
    "Package.swift",
    "Sources/main.swift",
    # Ruby
    "app.rb",
    "main.rb",
    "lib/app.rb",
    # PHP
    "index.php",
    "app.php",
    "public/index.php",
    # Scala
    "src/main/scala/Main.scala",
    # Haskell
    "Main.hs",
    "app/Main.hs",
    # Clojure
    "src/core.clj",
    "-main.clj",
    # Elixir
    "lib/application.ex",
    "mix.exs",
)

LINT_FILES = (
    ".eslintrc",
    ".eslintrc.json",
    ".eslintrc.js",
    ".eslintrc.cjs",
    ".eslintrc.yml",
    ".eslintrc.yaml",
    "eslint.config.js",
    "eslint.config.mjs",
    "eslint.config.cjs",
    ".prettierrc",
    ".prettierrc.json",
    ".prettierrc.js",
    ".prettierrc.yml",
    "prettier.config.js",
    "prettier.config.mjs",
    ".editorconfig",
    "tsconfig.json",
    "tsconfig.base.json",
    "tsconfig.build.json",
    ".golangci.yml",
    ".golangci.yaml",
    "setup.cfg",
    ".flake8",
    ".pylintrc",
    "mypy.ini",
    ".rubocop.yml",
    "phpcs.xml",
    "phpstan.neon",
    "biome.json",
    "biome.jsonc",
)

ENV_TEMPLATES = (
    ".env.example",
    ".env.template",
    ".env.sample",
    ".env.defaults",
    ".env.local.example",
)

SOURCE_EXTS = frozenset(
    {
        "ts",
        "tsx",
        "js",
        "jsx",
        "mjs",
        "cjs",
        "py",
        "go",
        "java",
        "kt",
        "rb",
        "php",
        "rs",
        "cs",
        "cpp",
        "c",
        "h",
        "ex",
        "exs",
        "swift",
        "scala",
        "clj",
        "cljs",
        "lua",
        "vim",
        "hs",
        "ml",
        "nim",
        "cr",
        "r",
        "jl",
        "groovy",
        "gradle",
    }
)

MONOREPO_FILES = ("pnpm-workspace.yaml", "lerna.json", "nx.json", "rush.json", "turbo.json", "moon.yml")
MONOREPO_DIRS = ("packages", "apps", "libs", "services", "modules")

CI_CD_CONFIGS = {
    ".github/workflows": "GitHub Actions",
    ".gitlab-ci.yml": "GitLab CI",
    "Jenkinsfile": "Jenkins",
    ".circleci/config.yml": "CircleCI",
    ".travis.yml": "Travis CI",
    "azure-pipelines.yml": "Azure Pipelines",
    "appveyor.yml": "AppVeyor",
    ".drone.yml": "Drone CI",
    ".woodpecker.yml": "Woodpecker CI",
    "bitbucket-pipelines.yml": "Bitbucket Pipelines",
}

CONTAINER_FILES = (
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    ".dockerignore",
    "Dockerfile.*",
    "k8s",
    "kustomization.yaml",
    "Chart.yaml",
    "Vagrantfile",
    "podman-compose.yml",
)

SECURITY_CONFIGS = (
    ".snyk",
    "security.txt",
    "SECURITY.md",
    ".dependabot.yml",
    ".whitesource",
    "sbom.json",
    "sbom.spdx",
    ".bandit.yaml",
)

PERFORMANCE_MARKERS = (
    "benchmark",
    "bench",
    "perf.data",
    "*.prof",
    "k6.js",
    "locustfile.py",
    "jmeter.jmx",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Scan the current directory (project root) and output discovery information "
        "for the acquire-codebase-knowledge skill.",
        add_help=True,
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Write output to FILE instead of stdout",
    )
    return parser.parse_args(argv)


def _resolve_root(root: Path | None) -> Path:
    return root if root is not None else Path.cwd()


def should_exclude(path: Path) -> bool:
    """Check if a path should be excluded from scanning."""
    return any(part in EXCLUDE_DIRS for part in path.parts)


def get_directory_tree(max_depth: int = TREE_MAX_DEPTH, root: Path | None = None) -> list[str]:
    """Get directory tree up to max_depth, capped at TREE_LIMIT entries."""
    base = _resolve_root(root)
    files: list[str] = []

    def walk(path: Path, depth: int) -> None:
        if depth > max_depth or len(files) >= TREE_LIMIT or should_exclude(path.relative_to(base)):
            return
        try:
            items = sorted(path.iterdir())
        except OSError:
            return
        for item in items:
            if len(files) >= TREE_LIMIT:
                return
            rel_path = item.relative_to(base)
            if should_exclude(rel_path):
                continue
            files.append(str(rel_path))
            if item.is_dir():
                walk(item, depth + 1)

    walk(base, 0)
    return files


def find_manifest_files(root: Path | None = None) -> list[str]:
    """Find manifest files matching patterns."""
    base = _resolve_root(root)
    found: set[str] = set()
    for pattern in MANIFESTS:
        if "*" in pattern:
            for path in base.glob(pattern):
                if path.is_file() and not should_exclude(path.relative_to(base)):
                    found.add(path.name)
        else:
            path = base / pattern
            if path.is_file():
                found.add(pattern)
    return sorted(found)


def read_file_preview(filepath: Path, max_lines: int = MANIFEST_PREVIEW_LINES) -> str:
    """Stream up to max_lines from filepath without reading the whole file into memory."""
    try:
        with filepath.open("r", encoding="utf-8", errors="replace") as f:
            lines = list(itertools.islice(f, max_lines + 1))
    except OSError as exc:
        return f"[Error reading file: {exc}]"

    if not lines:
        return "[Empty file]"

    preview = "".join(lines[:max_lines])
    if len(lines) > max_lines:
        preview += f"\n[TRUNCATED] Showing first {max_lines} lines."
    return preview


def find_entry_points(root: Path | None = None) -> list[str]:
    """Find entry point candidates, expanding glob patterns safely."""
    base = _resolve_root(root)
    found: set[str] = set()
    for candidate in ENTRY_CANDIDATES:
        if "*" in candidate:
            for path in base.glob(candidate):
                rel = path.relative_to(base)
                if path.is_file() and not should_exclude(rel):
                    found.add(rel.as_posix())
        else:
            path = base / candidate
            if path.is_file():
                found.add(candidate)
    return sorted(found)


def find_lint_config(root: Path | None = None) -> list[str]:
    """Find linting and formatting config files."""
    base = _resolve_root(root)
    return [filename for filename in LINT_FILES if (base / filename).exists()]


def find_env_templates(root: Path | None = None) -> list[tuple[str, Path]]:
    """Find environment variable templates."""
    base = _resolve_root(root)
    found: list[tuple[str, Path]] = []
    for filename in ENV_TEMPLATES:
        path = base / filename
        if path.exists():
            found.append((filename, path))
    return found


def search_todos(root: Path | None = None) -> list[str]:
    """Search production source files for whole-word TODO/FIXME/HACK comments."""
    base = _resolve_root(root)
    todos: list[str] = []

    for dirpath, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in TEST_EXCLUDE_DIRS)
        for filename in sorted(files):
            ext = Path(filename).suffix.lstrip(".")
            if ext not in SOURCE_EXTS:
                continue

            filepath = Path(dirpath) / filename
            try:
                with filepath.open("r", encoding="utf-8", errors="replace") as f:
                    for line_num, line in enumerate(f, 1):
                        if TODO_RE.search(line):
                            rel_path = filepath.relative_to(base)
                            todos.append(f"{rel_path}:{line_num}: {line.strip()}")
                            if len(todos) >= TODO_LIMIT:
                                return todos
            except OSError:
                continue

    return todos


def get_git_commits(root: Path | None = None) -> list[str]:
    """Get recent git commits."""
    base = _resolve_root(root)
    try:
        result = subprocess.run(
            ["git", "log", "--oneline", "-n", str(RECENT_COMMITS_LIMIT)],
            capture_output=True,
            text=True,
            cwd=base,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0 or not result.stdout.strip():
        return []
    return result.stdout.strip().split("\n")


def get_git_churn(root: Path | None = None) -> list[str]:
    """Get high-churn files from last 90 days."""
    base = _resolve_root(root)
    try:
        result = subprocess.run(
            ["git", "log", "--since=90 days ago", "--name-only", "--pretty=format:"],
            capture_output=True,
            text=True,
            cwd=base,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    files = [f.strip() for f in result.stdout.split("\n") if f.strip()]
    counts = Counter(files)
    churn = sorted(counts.items(), key=lambda item: item[1], reverse=True)
    return [f"{count:4d} {filename}" for filename, count in churn[:CHURN_LIMIT]]


def is_git_repo(root: Path | None = None) -> bool:
    """Check if the target directory is inside a git repository."""
    base = _resolve_root(root)
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True,
            cwd=base,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def detect_monorepo(root: Path | None = None) -> list[str]:
    """Detect monorepo signals."""
    base = _resolve_root(root)
    signals: list[str] = []

    for filename in MONOREPO_FILES:
        if (base / filename).exists():
            signals.append(f"Monorepo tool detected: {filename}")

    for dirname in MONOREPO_DIRS:
        if (base / dirname).is_dir():
            signals.append(f"Sub-package directory found: {dirname}/")

    pkg_json = base / "package.json"
    if pkg_json.is_file():
        try:
            content = pkg_json.read_text(encoding="utf-8", errors="replace")
            if '"workspaces"' in content:
                signals.append("package.json has 'workspaces' field (npm/yarn workspaces monorepo)")
        except OSError:
            pass

    return signals


def detect_ci_cd_pipelines(root: Path | None = None) -> list[str]:
    """Detect CI/CD pipeline configurations."""
    base = _resolve_root(root)
    pipelines: list[str] = []

    for config_path, pipeline_name in CI_CD_CONFIGS.items():
        path = base / config_path
        if path.is_file():
            pipelines.append(f"CI/CD: {pipeline_name}")
        elif path.is_dir():
            try:
                if any(path.glob("*.yml")) or any(path.glob("*.yaml")):
                    pipelines.append(f"CI/CD: {pipeline_name}")
            except OSError:
                continue

    return pipelines


def _describe_container_path(label: str, path: Path) -> str | None:
    if path.is_file():
        if "Dockerfile" in label:
            return f"Container: Docker ({label}) found"
        if "docker-compose" in label:
            return "Orchestration: Docker Compose found"
        if label.endswith((".yaml", ".yml")):
            return f"Container/Orchestration: {label}"
        return f"Container/Orchestration: {label} found"
    if path.is_dir():
        if label in {"k8s", "kubernetes"}:
            return "Orchestration: Kubernetes configs found"
        try:
            if any(path.glob("*.yml")) or any(path.glob("*.yaml")):
                return f"Container/Orchestration: {label}/ directory found"
        except OSError:
            return None
    return None


def detect_containers(root: Path | None = None) -> list[str]:
    """Detect containerization and orchestration configs without duplicates."""
    base = _resolve_root(root)
    containers: list[str] = []
    seen: set[str] = set()

    for config in CONTAINER_FILES:
        if "*" in config:
            for path in sorted(base.glob(config)):
                rel = path.relative_to(base)
                if should_exclude(rel):
                    continue
                msg = _describe_container_path(rel.as_posix(), path)
                if msg and msg not in seen:
                    seen.add(msg)
                    containers.append(msg)
        else:
            msg = _describe_container_path(config, base / config)
            if msg and msg not in seen:
                seen.add(msg)
                containers.append(msg)

    return containers


def detect_security_configs(root: Path | None = None) -> list[str]:
    """Detect security and compliance configurations."""
    base = _resolve_root(root)
    security: list[str] = []

    for config in SECURITY_CONFIGS:
        if (base / config).exists():
            config_name = config.replace(".yml", "").replace(".yaml", "").lstrip(".")
            security.append(f"Security: {config_name}")

    return security


def detect_performance_markers(root: Path | None = None) -> list[str]:
    """Detect performance testing and profiling markers."""
    base = _resolve_root(root)
    performance: list[str] = []
    seen: set[str] = set()

    for marker in PERFORMANCE_MARKERS:
        if "*" in marker:
            for path in sorted(base.glob(marker)):
                rel = path.relative_to(base)
                if should_exclude(rel):
                    continue
                msg = f"Performance: {rel.as_posix()} found"
                if msg not in seen:
                    seen.add(msg)
                    performance.append(msg)
        else:
            path = base / marker
            if path.is_dir():
                msg = f"Performance: {marker}/ directory found"
            elif path.is_file():
                msg = f"Performance: {marker} found"
            else:
                continue
            if msg not in seen:
                seen.add(msg)
                performance.append(msg)

    return performance


def collect_code_metrics(root: Path | None = None) -> dict[str, object]:
    """Collect code metrics: file counts by extension, source LOC, and largest files."""
    base = _resolve_root(root)
    by_extension: dict[str, int] = {}
    by_language: dict[str, int] = {}
    total_files = 0
    total_lines = 0

    lang_map = {
        "ts": "TypeScript",
        "tsx": "TypeScript/React",
        "js": "JavaScript",
        "jsx": "JavaScript/React",
        "py": "Python",
        "go": "Go",
        "java": "Java",
        "kt": "Kotlin",
        "rs": "Rust",
        "cs": "C#",
        "rb": "Ruby",
        "php": "PHP",
        "swift": "Swift",
        "scala": "Scala",
        "ex": "Elixir",
        "cpp": "C++",
        "c": "C",
        "h": "C Header",
        "clj": "Clojure",
        "lua": "Lua",
        "hs": "Haskell",
    }

    file_sizes: list[tuple[Path, int]] = []

    for dirpath, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for filename in files:
            filepath = Path(dirpath) / filename
            ext = filepath.suffix.lstrip(".")
            if not ext or ext in {"pyc", "o", "a", "so"}:
                continue
            try:
                size = filepath.stat().st_size
            except OSError:
                continue

            file_sizes.append((filepath.relative_to(base), size))
            total_files += 1
            by_extension[ext] = by_extension.get(ext, 0) + 1
            lang = lang_map.get(ext, "Other")
            by_language[lang] = by_language.get(lang, 0) + 1

            if ext in SOURCE_EXTS and size < 1_000_000:
                try:
                    with filepath.open("r", encoding="utf-8", errors="ignore") as f:
                        total_lines += sum(1 for _ in f)
                except OSError:
                    continue

    file_sizes.sort(key=lambda item: item[1], reverse=True)
    largest_files = [f"{f}: {s / 1024:.1f}KB" for f, s in file_sizes[:10]]

    return {
        "total_files": total_files,
        "by_extension": by_extension,
        "by_language": by_language,
        "total_lines": total_lines,
        "largest_files": largest_files,
    }


def print_section(title: str, content: list[str] | str, output_file: TextIO | None = None) -> None:
    """Print a section with title and content."""
    lines = [f"\n=== {title} ==="]
    if isinstance(content, list):
        lines.extend(content if content else ["None found."])
    else:
        lines.append(content)
    text = "\n".join(lines) + "\n"
    if output_file is not None:
        output_file.write(text)
    else:
        print(text, end="")


def _write_report(root: Path, output_file: TextIO | None) -> None:
    print_section(
        f"DIRECTORY TREE (max depth {TREE_MAX_DEPTH}, source files only)",
        get_directory_tree(root=root),
        output_file,
    )

    manifests = find_manifest_files(root=root)
    if manifests:
        manifest_content = [""]
        for manifest in manifests:
            manifest_content.append(f"--- {manifest} ---")
            if manifest == "bun.lockb":
                manifest_content.append("[Binary lockfile — see package.json for dependency details.]")
            else:
                manifest_content.append(read_file_preview(root / manifest))
        print_section("STACK DETECTION (manifest files)", manifest_content, output_file)
    else:
        print_section(
            "STACK DETECTION (manifest files)",
            ["No recognized manifest files found in project root."],
            output_file,
        )

    entries = find_entry_points(root=root)
    if entries:
        print_section("ENTRY POINTS", [f"Found: {e}" for e in entries], output_file)
    else:
        print_section(
            "ENTRY POINTS",
            ["No common entry points found. Check 'main' or 'scripts.start' in manifest files above."],
            output_file,
        )

    lint = find_lint_config(root=root)
    if lint:
        print_section("LINTING AND FORMATTING CONFIG", [f"Found: {cfg}" for cfg in lint], output_file)
    else:
        print_section(
            "LINTING AND FORMATTING CONFIG",
            ["No linting or formatting config files found in project root."],
            output_file,
        )

    envs = find_env_templates(root=root)
    if envs:
        env_content: list[str] = []
        for filename, filepath in envs:
            env_content.append(f"--- {filename} ---")
            env_content.append(read_file_preview(filepath))
        print_section("ENVIRONMENT VARIABLE TEMPLATES", env_content, output_file)
    else:
        print_section(
            "ENVIRONMENT VARIABLE TEMPLATES",
            [
                (
                    "No .env.example or .env.template found. Identify required environment variables "
                    "by searching the code and config for environment variable reads."
                )
            ],
            output_file,
        )

    todos = search_todos(root=root)
    print_section(
        "TODO / FIXME / HACK (production code only, test dirs excluded)",
        todos if todos else ["None found."],
        output_file,
    )

    if is_git_repo(root=root):
        commits = get_git_commits(root=root)
        print_section("GIT RECENT COMMITS (last 20)", commits if commits else ["No commits found."], output_file)
        churn = get_git_churn(root=root)
        print_section("HIGH-CHURN FILES (last 90 days, top 20)", churn if churn else ["None found."], output_file)
    else:
        print_section("GIT RECENT COMMITS (last 20)", ["Not a git repository or no commits yet."], output_file)
        print_section("HIGH-CHURN FILES (last 90 days, top 20)", ["Not a git repository."], output_file)

    monorepo = detect_monorepo(root=root)
    print_section("MONOREPO SIGNALS", monorepo if monorepo else ["No monorepo signals detected."], output_file)

    metrics = collect_code_metrics(root=root)
    metrics_output = [
        f"Total files scanned: {metrics['total_files']}",
        f"Total lines of code: {metrics['total_lines']}",
        "",
    ]
    by_language = metrics["by_language"]
    if isinstance(by_language, dict) and by_language:
        metrics_output.append("Files by language:")
        for lang, count in sorted(by_language.items(), key=lambda item: item[1], reverse=True):
            metrics_output.append(f"  {lang}: {count}")
    largest_files = metrics["largest_files"]
    if isinstance(largest_files, list) and largest_files:
        metrics_output.append("")
        metrics_output.append("Top 10 largest files:")
        metrics_output.extend(largest_files)
    print_section("CODE METRICS", metrics_output, output_file)

    ci_cd = detect_ci_cd_pipelines(root=root)
    print_section("CI/CD PIPELINES", ci_cd if ci_cd else ["No CI/CD pipelines detected."], output_file)

    containers = detect_containers(root=root)
    print_section(
        "CONTAINERS & ORCHESTRATION",
        containers if containers else ["No containerization configs detected."],
        output_file,
    )

    security = detect_security_configs(root=root)
    print_section("SECURITY & COMPLIANCE", security if security else ["No security configs detected."], output_file)

    performance = detect_performance_markers(root=root)
    print_section(
        "PERFORMANCE & TESTING",
        performance if performance else ["No performance testing configs detected."],
        output_file,
    )

    final_msg = "\n=== SCAN COMPLETE ===\n"
    if output_file is not None:
        output_file.write(final_msg)
    else:
        print(final_msg, end="")


def main(argv: list[str] | None = None) -> int:
    """Main entry point."""
    args = parse_args(argv)
    root = Path.cwd()

    try:
        with contextlib.ExitStack() as stack:
            output_file: TextIO | None = None
            if args.output:
                output_path = Path(args.output)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_file = stack.enter_context(output_path.open("w", encoding="utf-8"))
                print(f"Writing output to: {args.output}", file=sys.stderr)
            _write_report(root, output_file)
        return 0
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
