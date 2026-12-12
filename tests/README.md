# 测试集说明

本项目把「判得对」的基准数据与「跑得快 / 抗脏数据」的压力数据物理分开，两者不得混用。

## tests/gold/ —— 金标准（参与通过判定）

- `cases.jsonl`：60 例人工标注，负样本 30 例（占比 50%），覆盖七类负样本。
- `official_cases.jsonl`：复用 `domain/cases/` 的 28 例官方案例（R3/R4/R7/R8 子判定）。
- `ANNOTATION.md`：标注规范、角色、仲裁流程、防泄漏说明。
- 期望值由人工设定，`scripts/make_gold.py` 只做序列化，不调用判定内核反推。
- **只有本目录参与准确率 / 混淆矩阵判定**（任务 23）。

## tests/cases/ —— 官方案例原始副本

从 `domain/cases/` 复用的原始 JSON，保留 case_id 与 confidence，便于溯源核对。

## tests/stress/ —— 压力集（不参与通过判定）

- `make_stress_batch.py` 固定随机种子合成，数百至千级差异行，含脏行 / 缺列 / 长字段。
- **只做规模与鲁棒性验证**（任务 16 benchmark），禁止用 stress 结果声称准确率。
- 判定内核与 eval_harness 的准确率路径不得读取本目录。

## tests/fixtures/ —— 协议替身与小样例

字典样例、协议替身响应等，仅用于接口兼容性测试。替身不是最终对接方式。
