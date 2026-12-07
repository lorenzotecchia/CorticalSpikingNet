# Snellius environment: newest year module stack + a venv with Brian2. Source it from the repo root:
#   source snellius/env.sh      (the first time on a login node: compute nodes may not reach PyPI)
# Override with STACK=2025 or VENV=/path before sourcing.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then echo "Source this script: source snellius/env.sh"; exit 1; fi

module purge
# matplotlib brings Python, SciPy-bundle (numpy, scipy, pandas) and GCC of that stack. Its modules are only visible
# once the year stack is loaded, so load in two steps, taking the newest matplotlib the stack lists
load_stack() {
    module load "$1" || return 1
    local mpl; mpl=$(module -t avail matplotlib 2>&1 | grep '^matplotlib/' | sort -V | tail -1)
    [ -n "$mpl" ] && module load "$mpl"
}
if [ -n "${STACK:-}" ]; then
    load_stack "$STACK" || { echo "Stack $STACK or its matplotlib does not load"; return 1; }
else
    # Year stacks are modules named 2023, 2024, ...; take the newest that loads (a new year can be an empty placeholder)
    for STACK in $(module -t avail 2>&1 | sed 's|/$||; s|(default)||' | grep -E '^20[0-9]{2}$' | sort -r); do
        load_stack "$STACK" &>/dev/null && break # Lmod may print errors on stdout
        module purge; STACK=
    done
    [ -n "$STACK" ] || { echo "No year stack with matplotlib loads (try STACK=2025 source snellius/env.sh to see why)"; return 1; }
fi
python3 -c 'import sys; assert sys.version_info >= (3, 10)' || { echo "brian2 2.9.0 needs Python >= 3.10, got $(python3 --version)"; return 1; }

VENV=${VENV:-$PWD/.venv-$STACK}
if [ ! -x "$VENV/bin/python3" ]; then
    python3 -m venv --system-site-packages "$VENV" # Keep the stack's optimised numpy/scipy
    "$VENV/bin/pip" install --quiet brian2==2.9.0 hydra-core pyyaml || { rm -rf "$VENV"; return 1; }
fi
source "$VENV/bin/activate"
export EXPERIMENT_PATH=${EXPERIMENT_PATH:-$PWD/runs}
echo "Stack $STACK, $(python3 --version), brian2 $(python3 -c 'import brian2; print(brian2.__version__)'), runs -> $EXPERIMENT_PATH"
