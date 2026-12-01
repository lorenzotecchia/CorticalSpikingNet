# Snellius environment: newest year module stack + a venv with Brian2. Source it from the repo root:
#   source snellius/env.sh      (the first time on a login node: compute nodes may not reach PyPI)
# Override with STACK=2025 or VENV=/path before sourcing.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then echo "Source this script: source snellius/env.sh"; exit 1; fi

module purge
# Year stacks are modules named 2023, 2024, 2025, ...; take the newest one
STACK=${STACK:-$(module -t avail 2>&1 | sed 's|/$||; s|(default)||' | grep -E '^20[0-9]{2}$' | sort | tail -1)}
STACK=${STACK:-2025}
module load "$STACK" matplotlib # matplotlib brings Python, SciPy-bundle (numpy, scipy, pandas) and GCC of that stack

VENV=${VENV:-$HOME/venvs/corticalspikingnet-$STACK}
if [ ! -x "$VENV/bin/python3" ]; then
    python3 -m venv --system-site-packages "$VENV" # Keep the stack's optimised numpy/scipy
    "$VENV/bin/pip" install --quiet brian2==2.9.0 hydra-core pyyaml || { rm -rf "$VENV"; return 1; }
fi
source "$VENV/bin/activate"
export EXPERIMENT_PATH=${EXPERIMENT_PATH:-$PWD/runs}
echo "Stack $STACK, $(python3 --version), brian2 $(python3 -c 'import brian2; print(brian2.__version__)'), runs -> $EXPERIMENT_PATH"
