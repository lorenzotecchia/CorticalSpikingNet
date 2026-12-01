# Snellius environment: newest year module stack + a venv with Brian2. Source it from the repo root:
#   source snellius/env.sh      (the first time on a login node: compute nodes may not reach PyPI)
# Override with STACK=2025 or VENV=/path before sourcing.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then echo "Source this script: source snellius/env.sh"; exit 1; fi

module purge
# matplotlib brings Python, SciPy-bundle (numpy, scipy, pandas) and GCC of that stack
if [ -n "${STACK:-}" ]; then
    module load "$STACK" matplotlib || return 1
else
    # Year stacks are modules named 2023, 2024, ...; take the newest that loads (a new year can be an empty placeholder)
    for STACK in $(module -t avail 2>&1 | sed 's|/$||; s|(default)||' | grep -E '^20[0-9]{2}$' | sort -r); do
        module load "$STACK" matplotlib &>/dev/null && break # Lmod may print errors on stdout
        module purge; STACK=
    done
    [ -n "$STACK" ] || { echo "No year stack with matplotlib loads"; return 1; }
fi
python3 -c 'import sys; assert sys.version_info >= (3, 10)' || { echo "brian2 2.9.0 needs Python >= 3.10, got $(python3 --version)"; return 1; }

VENV=${VENV:-$HOME/venvs/corticalspikingnet-$STACK}
if [ ! -x "$VENV/bin/python3" ]; then
    python3 -m venv --system-site-packages "$VENV" # Keep the stack's optimised numpy/scipy
    "$VENV/bin/pip" install --quiet brian2==2.9.0 hydra-core pyyaml || { rm -rf "$VENV"; return 1; }
fi
source "$VENV/bin/activate"
export EXPERIMENT_PATH=${EXPERIMENT_PATH:-$PWD/runs}
echo "Stack $STACK, $(python3 --version), brian2 $(python3 -c 'import brian2; print(brian2.__version__)'), runs -> $EXPERIMENT_PATH"
