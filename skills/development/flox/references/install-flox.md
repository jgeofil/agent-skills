Install the current release. There is a FLOX_VERSION escape hatch for the
rare case that needs a specific one, but do not reach for it unasked: an
older CLI is a source of bugs that are already fixed, and a version chosen
from memory is usually stale.

macOS gets the .pkg, Debian/Ubuntu the .deb via apt, Fedora/RHEL the
.rpm via dnf or yum. The script prints each sudo command before running
it.

What it does about an existing Flox depends on who owns that install. A
.pkg-owned Flox on macOS is upgraded in place, the same as re-running the
installer by hand. A Homebrew or nix profile install keeps its owner: the
script stops and prints that owner's upgrade command. FLOX_FORCE_INSTALL=1
overrides the refusal when an install needs repair.

It also refuses, rather than guessing, on an existing Nix installation —
the native packages would reconfigure it — and on immutable ostree
distributions, openSUSE and SLES, and RPM systems with neither dnf nor
yum. The Nix case has its own route, nix profile install github:flox/flox/latest; the others have no supported path, so send the user
to https://flox.dev/docs/install-flox/install.md rather than improvising one.

Package managers are also the answer when the user wants their own tooling to
own upgrades — though of these, only Homebrew and the repositories below
actually do that; a downloaded .deb or .rpm installs once and is upgraded
by hand:

# macOS — Homebrew
brew install flox

# Debian/Ubuntu — .deb from flox.dev/docs/install-flox/install.md, then:
sudo apt install /path/to/flox.deb

# RPM (RedHat/CentOS/Amazon Linux) — .rpm from the same page:
sudo rpm -ivh /path/to/flox.rpm

For APT/YUM repositories that keep Flox updated through the system package
manager, see https://flox.dev/docs/tutorials/installing-from-repo.md