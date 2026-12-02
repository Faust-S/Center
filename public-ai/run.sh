#!/usr/bin/env bash
set -euo pipefail
root="$PWD/public-ai"
fetch() {
  git init -q upstream
  git -C upstream remote add origin "https://github.com/$1.git"
  git -C upstream fetch -q --depth=1 origin "$2"
  git -C upstream checkout -q --detach FETCH_HEAD
  test "$(git -C upstream rev-parse HEAD)" = "$2"
  echo "ORIGINAL $1 $2"
  cd upstream
}
cpu_torch() {
  python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1
}
case "$1" in
pyepo)
  fetch khalil-research/PyEPO e5d768e2749bccdeba7494b4ec848c3eb3ffbd25
  cpu_torch
  python -m pip install numpy==1.26.4 scipy==1.13.1 scikit-learn==1.5.2 pathos==0.3.3 tqdm==4.67.1 ortools==9.11.4210 networkx==3.3 pytest==8.3.4
  export PYTHONPATH="$PWD/pkg"
  cd pkg
  python -m pytest -q tests/test_20_data_gen.py tests/test_85_backend_pipeline.py
  python "$root/pyepo_check.py"
  ;;
inventory-rl)
  fetch r2barati/gym-invmgmt c942b80ca549cf02d673ce5104d8f03c60e0265b
  cpu_torch
  python -m pip install numpy==1.26.4 scipy==1.13.1 networkx==3.3 matplotlib==3.9.2 PyYAML==6.0.2 gymnasium==1.0.0 stable-baselines3==2.4.1 pytest==8.3.4
  export PYTHONPATH="$PWD:$PWD/examples"
  python -m pytest -q tests/test_env_contracts.py tests/test_support_contracts.py tests/test_observation_kpi.py tests/test_wrappers_env.py
  python examples/run_heuristic.py
  python "$root/inventory_check.py"
  ;;
supchain)
  fetch Damon-GSY/SC-bench 28d500d42d1710b99a501204f2bd2ba2b78ad070
  python -m pip install numpy==1.26.4 pandas==2.2.3
  export PYTHONPATH="$PWD"
  python "$root/supchain_check.py"
  ;;
*) exit 2 ;;
esac
python -m pip freeze
echo "PUBLIC_AI_BENCHMARK_PASS $1"
