Package Installation Basics

The [install] table specifies packages to install.

[install]
ripgrep.pkg-path = "ripgrep"
pip.pkg-path = "python310Packages.pip"

Package Descriptors

Each entry has:

- Key: Install ID (e.g., ripgrep, pip) - your reference name for the package
- Value: Package descriptor - specifies what to install

Catalog Descriptors (Most Common)

Options for packages from the Flox catalog:

[install]
example.pkg-path = "package-name"           # Required: location in catalog
example.pkg-group = "mygroup"               # Optional: group packages together
example.version = "1.2.3"                   # Optional: prefer a versioned pkg-path — see below
example.systems = ["x86_64-linux"]          # Optional: limit to specific platforms
example.priority = 3                        # Optional: resolve file conflicts (lower = higher priority)

Key Options Explained:

pkg-path (required)

- Location in the package catalog
- Can be simple ("ripgrep") or nested ("python310Packages.pip")
- Can use array format: ["python310Packages", "pip"]

pkg-group

- Groups packages that work well together
- Packages without explicit group belong to default group
- Groups upgrade together to maintain compatibility
- Use different groups to avoid version conflicts

version

- Exact: "1.2.3"
- Semver ranges: "^1.2", ">=2.0"
- Partial versions act as wildcards: "1.2" = latest 1.2.X

Prefer a versioned pkg-path over a version range. This ladder answers
one question — how to name a package version. It does not rank how much a
pin costs you; that is the floxify skill's pin-consequence gradation, which
asks a different question (how much to freeze) and answers it differently.
The catalog already encodes major versions in package names — check what it
carries today with flox search nodejs_ / flox search python3 rather than
trusting the examples below, which age. Reach for these first, in this order:

1. Versioned pkg-path, no version field — nodejs.pkg-path = "nodejs_22". Says "Node 22, newest patch" and keeps receiving patch
   updates as the catalog moves. Keep the install id unversioned (nodejs,
   not nodejs_22) so a major bump does not rename every reference to it.
2. Partial literal pin — version = "22" or "22.11", for a package
   with no versioned name. Resolves to the newest match within that line.
3. Exact pin — version = "22.11.0", when something in the repo pins an
   exact patch (.nvmrc, .python-version, rust-toolchain.toml). This
   composes with rung 1 rather than replacing it — emit version
   alongside the versioned pkg-path:
   # eval: skip fragment - package descriptors, go under [install]
   nodejs.pkg-path = "nodejs_22"
   nodejs.version = "22.11.0"    # .nvmrc pins this exact patch
   Exact pins are the most consequential form: each one freezes a package to
   a single catalog entry, and stacking several is what produces
   constraints for group 'toplevel' are too tight. Add one only when the
   repo asks for it, and be ready to split a package group if it does.
4. Semver range — "^22.0", ">=22". Valid, and Flox resolves it, but
   the last resort for naming a version. See below.

Use the exact version string flox show prints, not a normalized guess
— this governs rungs 2 and 3 alike. Some pages carry a name prefix:
python312's versions read python3-3.12.14, so both version = "3.12.14"
and the partial version = "3.12" fail to resolve against it.

Never infer a version ceiling from the bare name: flox show ruby tops out
in the 3.4.x line, while the versioned ruby_4_0 carries a 4.x line the bare
name does not reach at all. Query the versioned pkg-path directly. The
catalog moves forward — verify any version named in this guidance against
today's flox show before relying on it.

Two reasons the range sits last. It is less precise than it looks — "^22.0"
and nodejs_22 express the same intent, but only the second one survives a
reader asking "which Node is this?". And a range is not verifiable: it names a
constraint rather than a catalog version, so tooling that checks a manifest
against the catalog (floxify's verify.py, for one) cannot tell which
version applies and records the entry as unchecked rather than confirmed. A
versioned pkg-path or a literal pin gets checked; a range silently drops out
of verification.

systems

- Constrains package to specific platforms
- Options: "x86_64-linux", "x86_64-darwin", "aarch64-linux", "aarch64-darwin"
- Defaults to manifest's options.systems if omitted
- Rely on the default enabled set (Flox >= 1.15: aarch64-darwin,
  aarch64-linux, x86_64-linux). Declare systems to LIMIT an
  environment to a known-working subset (e.g. CUDA: Linux only)

priority

- Resolves file conflicts between packages
- Default: 5
- Lower number = higher priority wins conflicts
- Critical for CUDA packages (see references/cuda.md)

Practical Examples

# Platform-specific Python (constrain per package with <id>.systems)
[install]
python.pkg-path = "python311Full"
python.systems = ["x86_64-linux", "aarch64-linux"]  # Linux only
uv.pkg-path = "uv"
uv.systems = ["x86_64-linux", "aarch64-linux"]

# Versioned pkg-path with custom priority — every key is <id>.-prefixed under [install]
nodejs.pkg-path = "nodejs_22"
nodejs.priority = 1  # Takes precedence in conflicts

# Separate package groups to avoid version conflicts
gcc.pkg-path = "gcc12"
gcc.pkg-group = "stable"

Language-Specific Patterns

Python Virtual Environments

venv creation pattern: Always check existence before activation:

if [ ! -d "$venv" ]; then
  uv venv "$venv" --python python3
fi
# Guard activation - venv creation might not be complete
if [ -f "$venv/bin/activate" ]; then
  source "$venv/bin/activate"
fi

Key patterns:

- venv location: Always use $FLOX_ENV_CACHE/venv - survives environment rebuilds
- uv with venv: Use uv pip install --python "$venv/bin/python" NOT "$venv/bin/python" -m uv
- Cache dirs: Set UV_CACHE_DIR and PIP_CACHE_DIR to $FLOX_ENV_CACHE subdirs
- Dependency installation flag: Touch $FLOX_ENV_CACHE/.deps_installed to prevent reinstalls

C/C++ Development

- Package Names: gbenchmark not benchmark, catch2_3 for Catch2, gcc13/clang_18 for specific versions
- System Constraints: Linux-only tools need explicit systems: valgrind.systems = ["x86_64-linux", "aarch64-linux"]
- Essential Groups: Separate compilers, build, debug, testing, libraries groups prevent conflicts
- libstdc++ Access: ALWAYS include gcc-unwrapped for C++ stdlib headers/libs (gcc alone doesn't expose them):

# eval: skip fragment - package descriptors, go under [install]
gcc-unwrapped.pkg-path = "gcc-unwrapped"
gcc-unwrapped.priority = 5
gcc-unwrapped.pkg-group = "libraries"

Node.js Development

- Package managers: Install nodejs (includes npm); add yarn or pnpm separately if needed
- Version pinning: Use the versioned pkg-path for an LTS line — nodejs.pkg-path = "nodejs_22", no version field. Add version = "22.11.0" alongside it when the repo pins an exact patch (.nvmrc, .node-version). Check which majors the catalog carries with flox search nodejs_
- Global tools pattern: Use npx for one-off tools, install commonly-used globals in manifest

Platform-Specific Patterns

# Platform-preferred compilers
gcc.pkg-path = "gcc"
gcc.systems = ["x86_64-linux", "aarch64-linux"]