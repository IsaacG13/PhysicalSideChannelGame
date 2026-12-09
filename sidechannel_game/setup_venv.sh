#!/usr/bin/env bash
# setup_venv.sh -- Linux (and macOS): create a Python virtual environment for
# the game in sidechannel_game/.venv and install what it needs.
#
#   ./setup_venv.sh          set up (safe to run again: it only adds what's missing)
#   ./run.sh                 start the game with that environment
#
# Use another Python:     PYTHON=python3.12 ./setup_venv.sh
# Start from scratch:     rm -rf .venv && ./setup_venv.sh
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
VENV=".venv"

say()  { printf '\n==> %s\n' "$*"; }
fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

# --- 1. Python itself -----------------------------------------------------------
command -v "$PY" >/dev/null 2>&1 || fail "'$PY' was not found. Install Python 3.9 or newer:
    Debian/Ubuntu:  sudo apt install python3
    Fedora:         sudo dnf install python3
    Arch:           sudo pacman -S python"
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 9))' \
    || fail "$("$PY" --version 2>&1) is too old: the game needs Python 3.9 or newer."
say "Using $("$PY" --version 2>&1) at $(command -v "$PY")"

# --- 2. Tkinter (comes from the system, pip can't install it) -----------------------
"$PY" -c 'import tkinter' 2>/dev/null || fail "Tkinter is missing for $PY. Install it, then run this again:
    Debian/Ubuntu:  sudo apt install python3-tk
    Fedora:         sudo dnf install python3-tkinter
    Arch:           sudo pacman -S tk"

# --- 3. The virtual environment ------------------------------------------------------
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -m pip --version >/dev/null 2>&1; then
    say "Creating the virtual environment in sidechannel_game/$VENV"
    rm -rf "$VENV"
    if ! "$PY" -m venv "$VENV" || ! "$VENV/bin/python" -m pip --version >/dev/null 2>&1; then
        rm -rf "$VENV"
        PYVER="$("$PY" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
        fail "Python could not create a virtual environment (the venv module is missing).
    Debian/Ubuntu:  sudo apt install python3-venv   (or python${PYVER}-venv)
    then run ./setup_venv.sh again."
    fi
else
    say "Virtual environment already exists: sidechannel_game/$VENV"
fi
VPY="$VENV/bin/python"

# --- 4. Packages -----------------------------------------------------------------------
say "Installing packages (NumPy, Matplotlib, pygame)"
"$VPY" -m pip install --upgrade pip >/dev/null
"$VPY" -m pip install "numpy>=1.21" "matplotlib>=3.5"
if ! "$VPY" -m pip install "pygame>=2.1"; then
    say "pygame did not install; trying pygame-ce (works the same for this game)"
    "$VPY" -m pip install pygame-ce \
        || printf '\nWARNING: no pygame: the game will run without sound.\n'
fi

# --- 5. Check -------------------------------------------------------------------------
"$VPY" -c 'import tkinter, numpy, matplotlib' || fail "The packages did not import correctly."
say "Done. Start the game with:   ./run.sh"
