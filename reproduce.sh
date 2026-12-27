#!/usr/bin/env bash
# From an unpacked release, create a project-only environment and rebuild offline results.
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  py="${PYTHON:-python3.12}"
  if ! command -v "$py" >/dev/null; then
    echo "Python 3.12 required. Set PYTHON to your interpreter path." >&2
    exit 1
  fi
  "$py" -m venv .venv
fi
python_bin=.venv/bin/python
"$python_bin" -c 'import sys; assert sys.version_info[:2] == (3, 12), "Use a Python 3.12 virtual environment"'
"$python_bin" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.lock
export LOKY_MAX_CPU_COUNT=1
for step in analyze walkforward calendar_audit extensions_eval publish; do
  "$python_bin" -m "src.$step"
done
"$python_bin" -m unittest discover -s tests -v
