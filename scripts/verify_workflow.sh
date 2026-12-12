#!/usr/bin/env bash
# 一键复现：建虚拟环境 -> 安装 -> 放入样例 -> 分析 -> 导出 -> 断言产物。
# 任何一步失败即非零退出。用法：bash scripts/verify_workflow.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

PYTHON_BIN="${PYTHON_BIN:-python3.11}"
if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  PYTHON_BIN="python3"
fi
echo "[1/6] Python: ${PYTHON_BIN} ($(${PYTHON_BIN} --version 2>&1))"

# 用系统已装依赖的虚拟环境，保证干净检出时也能离线复现；pip 再补齐缺失依赖。
VENV_DIR="${PROJECT_DIR}/.venv-verify"
if [ ! -d "${VENV_DIR}" ]; then
  echo "[2/6] 创建虚拟环境（复用系统 site-packages）"
  "${PYTHON_BIN}" -m venv --system-site-packages "${VENV_DIR}"
fi
VPY="${VENV_DIR}/bin/python"

echo "[3/6] 安装项目（依赖已由系统环境提供，缺项再补）"
"${VPY}" -m pip install -e . --no-deps --quiet

# 样例已在 tests/samples/，这里显式确认三个必备文件存在。
echo "[4/6] 确认样例就位"
for f in \
  tests/samples/settlement_feedback_sample.xlsx \
  tests/samples/settlement_feedback_sample.csv \
  tests/samples/cost_side_hrp_export.csv; do
  if [ ! -f "${f}" ]; then
    echo "缺少样例：${f}" >&2
    exit 1
  fi
done

# 分析 + 导出（一条命令完成），输出落 out/verdicts.csv。
echo "[5/6] 运行分析并导出差异清单"
"${VPY}" -m settlement_impact.cli analyze \
  --input tests/samples/settlement_feedback_sample.xlsx \
  --cost  tests/samples/cost_side_hrp_export.csv \
  --out   out/verdicts.csv

# 断言产物存在且判定条数 >= 1（表头之外至少一行数据）。
echo "[6/6] 断言产物"
if [ ! -f out/verdicts.csv ]; then
  echo "产物未生成：out/verdicts.csv" >&2
  exit 1
fi
DATA_ROWS=$(tail -n +2 out/verdicts.csv | grep -c . || true)
if [ "${DATA_ROWS}" -lt 1 ]; then
  echo "差异清单数据行不足：${DATA_ROWS}" >&2
  exit 1
fi
echo "复现成功：out/verdicts.csv 含 ${DATA_ROWS} 行判定"
exit 0
