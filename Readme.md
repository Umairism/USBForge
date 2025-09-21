# USBForge — Rufus-style USB writer for Linux (Prototype)

> **Short:** USBForge ek Rufus-jaesa tool hai jo Linux par bootable USB banata hai. Is README ka maksad project ki direction, setup, aur development workflow clear karna hai.

---

## Table of Contents

1. Overview
2. Goals (MVP & Future)
3. High-level architecture
4. Safety & legal disclaimers
5. Prerequisites (system dependencies)
6. Quickstart — Development (Python PyQt prototype)
7. CLI usage examples (prototype)
8. Packaging & distribution
9. Testing (VM / QEMU)
10. CI / Pre-commit / Code quality
11. Contribution guidelines
12. Roadmap
13. License & trademark note

---

## 1) Overview

USBForge ek open tool hai jiska maksat hai easy, safe, aur predictable tarike se bootable USB banana for Windows/Linux ISOs on Linux systems. Ye tool do layers se bana hoga:

* Frontend (GUI) — user-friendly interface, PyQt5 prototype
* Backend (privileged) — disk operations, partitioning, fs, wim handling

Target users: sysadmins, power-users, devs jo Linux se Windows ya Linux installers create karte hain.

## 2) Goals

**MVP (must-have)**

* ISO select karne ka GUI element
* Target USB drive ka safe selection UI (device icons, size, model)
* Mode select: `UEFI`, `Legacy`, `UEFI+Legacy` (auto-detect)
* Filesystem choice: FAT32 / NTFS with automatic WIM handling (split) for >4GB
* Dry-run mode
* Two-step wipe confirmation + checksum verification option

**Future / Nice-to-have**

* Multiple ISO support (Ventoy-like mode)
* Persistent storage for Linux live ISOs
* Polkit backend for non-root GUI
* AppImage / Flatpak packaging
* Auto-update / telemetry (opt-in)

## 3) High-level architecture

* `frontend/` — PyQt5 GUI (non-root). Shows devices, ISO preview, progress, logs.
* `backend/` — small privileged binary or service. Responsible for:

  * partitioning (sgdisk/parted)
  * mkfs (dosfstools, ntfs-3g), mounting/unmounting
  * WIM operations (wimlib-imagex) for splitting/extract
  * copying (rsync) and final sync
  * logging to `/var/log/usbforge.log`
* `cli/` — prototype CLI wrapper jo backend ko call kare. Useful for CI/tests.
* `docs/` — design notes, security audit checklist.

Communication: frontend <-> backend via DBus or local unix socket with polkit auth.

## 4) Safety & legal disclaimers (READ CAREFULLY)

* **Ye tool direct disk writes karega.** Galat device select karne se data permanent lose ho sakta hai.
* Hamesha `dry-run` aur `--no-wipe` options use karo during development.
* Do confirmations required before any destructive operation.
* Hum Rufus ka code copy nahi karenge. Is project ko original rakho. Kisi proprietary Windows binary ko distribute mat karo.

## 5) Prerequisites (system deps)

*Note: package names distro-wise vary. Example commands di gayi hain. Adjust according to distro.*

**System tools required**

* `parted`, `sgdisk` (gdisk)
* `mkfs.vfat` (dosfstools), `mkfs.ntfs` or `ntfs-3g` (for NTFS)
* `wimlib-imagex` (WIM split/extract)
* `rsync`, `udisks2` (optional), `udevadm`
* `grub-install` (optional, legacy support)
* `qemu` / `ovmf` (for testing)

**Python dev stack (prototype GUI)**

* Python 3.10+
* `PyQt5` or `PySide6`
* `pyudev` or `psutil` (device enumeration)
* `click` or `argparse` for CLI

**Example (Debian/Ubuntu, adjust names)**

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip python3-pyqt5 rsync parted gdisk dosfstools ntfs-3g wimlib-imagex udisks2 qemu-system-x86
```

**Example (Fedora)**

```bash
sudo dnf install -y python3 python3-virtualenv python3-pip python3-qt5 rsync parted gdisk dosfstools ntfs-3g wimlib udisks2 qemu-system-x86
```

## 6) Quickstart — Development (Python prototype)

**Repo layout (suggested)**

```
usbforge/
├─ frontend/        # PyQt app
│  └─ app.py
├─ backend/         # privileged helper (Rust or Python wrapper)
│  └─ usb_backend.py
├─ cli/
│  └─ usbforge-cli.py
├─ docs/
├─ tests/
├─ requirements.txt
└─ README.md
```

**Setup**

```bash
git clone <repo-url>
cd usbforge
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Run GUI (dev)**

```bash
# run GUI in dev mode (backend calls are mocked by default)
python frontend/app.py
```

**Run CLI (dev)**

```bash
python cli/usbforge-cli.py --iso path/to/Windows11.iso --device /dev/sdX --mode uefi --dry-run
```

## 7) CLI usage examples (prototype)

```bash
# dry-run (no disk writes)
python cli/usbforge-cli.py --iso Win11.iso --device /dev/sdb --mode uefi --dry-run

# real run (interactive confirmation)
sudo python cli/usbforge-cli.py --iso Win11.iso --device /dev/sdb --mode uefi

# force NTFS and WIM split
sudo python cli/usbforge-cli.py --iso Win11.iso --device /dev/sdb --fs ntfs --split-wim
```

## 8) Packaging & distribution

* Dev prototype: ship as Python package with entry points.
* End-user deliverable: build as **AppImage** or **Flatpak**. AppImage simplest for wide Linux support.
* Privileged backend: build as native binary (Rust recommended) and package via deb/rpm. Install polkit rules to allow GUI to request required actions.

## 9) Testing

**VM test via raw image**

1. Write USB to image for non-destructive test:

```bash
sudo dd if=/dev/sdb of=usb.img bs=4M status=progress
```

2. Boot with QEMU:

```bash
qemu-system-x86_64 -m 2G -drive file=usb.img,format=raw
```

**UEFI test (OVMF)**

```bash
# install OVMF / ovmf package from distro
qemu-system-x86_64 -m 2G -bios /usr/share/ovmf/OVMF_CODE.fd -drive file=usb.img,format=raw
```

## 10) CI / Pre-commit / Code quality

* Add `pre-commit` with hooks: `black`, `ruff`/`flake8`, `isort` for Python.
* GitHub Actions job matrix:

  * Lint (black --check, ruff)
  * Unit tests (pytest)
  * Build backend (cargo build --release) if using Rust

Sample minimal `pre-commit` hooks:

```yaml
repos:
- repo: https://github.com/psf/black
  rev: stable
  hooks:
    - id: black
- repo: https://github.com/charliermarsh/ruff-pre-commit
  rev: stable
  hooks:
    - id: ruff
```

## 11) Contribution guidelines

* One feature per PR
* Small commits. Use commit message convention: `type(scope): short summary` e.g. `feat(gui): add device list`
* Add tests for critical logic (WIM split, device detection)
* Review checklist: README updated, changelog entry, tests added, lint pass

## 12) Roadmap (short)

* [ ] Stable PyQt GUI with device enumeration
* [ ] Backend privileged service (Rust) + polkit integration
* [ ] WIM split & NTFS logic robust
* [ ] Ventoy-like multi-ISO mode
* [ ] Packaging AppImage / Flatpak

## 13) License & trademark note

* Recommend license: **MIT** (permissive) or **GPLv3** (copyleft). Decide and add `LICENSE` file.
* **Do not** copy Rufus source code or use Rufus trademarked names in releases. Use original project name and assets.

---

## Quick checklist before any destructive run (MUST)

1. Device correctly identified (by size and model)
2. Backup any important data on that device
3. Run `--dry-run` first
4. Confirm two interactive prompts
5. Check log file `/var/log/usbforge.log` after operation

---

If chaho main abhi `frontend/app.py` ke liye minimal PyQt skeleton aur `cli/usbforge-cli.py` ka prototype bana ke push kar doon. Batao kaunsa language stack final rakhna hai agar tumhare paas preference ho (Python-only prototype ya Rust core + PyQt frontend).
