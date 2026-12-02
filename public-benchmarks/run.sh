#!/usr/bin/env bash
set -euo pipefail
export PYTHONUNBUFFERED=1
script="$PWD/public-benchmarks/check.py"
fetch() {
  git init -q upstream
  git -C upstream remote add origin "https://github.com/$1.git"
  git -C upstream fetch -q --depth=1 origin "$2"
  git -C upstream checkout -q --detach FETCH_HEAD
  test "$(git -C upstream rev-parse HEAD)" = "$2"
  echo "ORIGINAL $1 $2"
}
case "$1" in
stockpyl)
  fetch LarrySnyder/stockpyl 0bae176c9671ad73bbe1f2fbe34f503fdf48349d
  python -m pip install numpy==1.23.5 scipy==1.10.0 networkx==2.8.8 matplotlib==3.7.5 jsonpickle==3.0.3 tabulate==0.9.0 tqdm==4.66.5
  cd upstream
  export PYTHONPATH="$PWD/src"
  python "$script" stockpyl
  python -m unittest -v tests.test_eoq.TestEconomicOrderQuantity tests.test_ssm_serial.TestOptimizeBaseStockLevels.test_example_6_1 tests.test_ssm_serial.TestOptimizeBaseStockLevels.test_example_6_1_from_network tests.test_ssm_serial.TestOptimizeBaseStockLevels.test_example_6_1_alternate_indexing tests.test_ssm_serial.TestNewsvendorHeuristic.test_example_6_1 tests.test_ssm_serial.TestNewsvendorHeuristic.test_example_6_1_from_network
  ;;
supplynetpy)
  fetch SupplyChainSimulation/SupplyNetPy c4a61632a80d5eaea130e0142e89ea5f123f2868
  python -m pip install simpy==4.1.1 networkx==3.3 matplotlib==3.9.2 pytest==8.3.4
  cd upstream
  export PYTHONPATH="$PWD/src"
  python "$script" supplynetpy
  python -m pytest -q tests/test_core.py tests/test_utilities.py -k 'TestRawMaterial or TestProduct or TestSSReplenishment or TestRQReplenishment or TestPeriodicReplenishment or TestSelect'
  ;;
mpi-sppy)
  fetch Pyomo/mpi-sppy 1bd99f9e2d446a34e9ca6c569e133ee543c4bc3c
  python -m pip install numpy==1.26.4 scipy==1.13.1 pyomo==6.9.5 highspy==1.12.0
  cd upstream
  export PYTHONPATH="$PWD:$PWD/examples/farmer"
  python "$script" mpi-sppy
  ;;
*) exit 2;;
esac
python -m pip freeze
echo "PUBLIC_UPSTREAM_BENCHMARK_PASS $1"
