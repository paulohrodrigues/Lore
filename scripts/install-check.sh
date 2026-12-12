#!/usr/bin/env bash
# Run from the project root with uv and Bash (Git Bash on Windows).
set -euo pipefail
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
root=$scratch
if command -v cygpath >/dev/null; then
    root=$(cygpath -m "$scratch")
fi
export UV_CACHE_DIR="$root/cache"
export UV_PYTHON_INSTALL_DIR="$root/python"
export UV_PROJECT_ENVIRONMENT="$root/venv"
export UV_MANAGED_PYTHON=1
uv --version
start=$SECONDS
uv python install --no-bin 3.12
sync=(sync --python 3.12 --locked --no-editable --no-dev --group native)
uv "${sync[@]}"
echo "cold_install_seconds=$((SECONDS - start))"
python="$scratch/venv/bin/python"
if [[ -f "$scratch/venv/Scripts/python.exe" ]]; then
    python="$scratch/venv/Scripts/python.exe"
fi
"$python" scripts/native_check.py
start=$SECONDS
uv "${sync[@]}" --offline --reinstall
echo "offline_reinstall_seconds=$((SECONDS - start))"
"$python" scripts/native_check.py
