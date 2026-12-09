#!/usr/bin/env bash
# run.sh -- start the game with the virtual environment made by setup_venv.sh.
# Extra options are passed on, e.g.  ./run.sh --new   or   ./run.sh --seed 1234
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    echo "No virtual environment yet. Run ./setup_venv.sh first." >&2
    exit 1
fi
exec .venv/bin/python 576_PhysicalSideChannelAttackGame.py "$@"
