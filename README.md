# 医保清算科室影响分析系统

> 医保办把清算反馈文件放进投递目录，系统当场刷出按科室分组的差异清单：每条差异都能点开看到
> **结算清单原始行、院内成本表对应行、制度条款原文（含文号）**三处出处，金额差额与判定依据一栏看清，
> 剩下的由结算专员逐条确认。

医保结算反馈（医保清算）和院内成本（HRP 会计科目）是两套口径。医保办每月/每季把清算反馈发下来，
结算专员要做的不是「把表抄进 Excel」，而是回答三个问题：**这期哪几个科室的钱对不上？对不上的是哪几笔？
依据是什么？** 本系统把这件事从「人肉 VLOOKUP + 翻制度条款」变成「一次落盘、一条差异三处出处」。

---

## 适用场景 / 目标岗位

| 岗位 | 什么时候用 | 得到什么 |
|------|------------|----------|
| 医保办结算专员 | 月结或季结后，医保清算反馈文件落地到经营分析会前一两天 | 按科室分组的差异清单，每条带三处依据锚点与金额差额，可逐条确认后再装订成会材料 |
| 财务成本岗 | 收到差异清单后，需要核对院内成本侧口径 | 院内成本表对应行（会计科目分项 + 成本凭证号 + 小计），与医保结算金额的差额逐笔可查 |
| 运营分析岗 | 经营分析会前要材料 | 已确认与待核实分列的清单导出，附结算清单流水号可点回原始行 |
| 医保办主任 | 确认后要派单到科室 | 每条差异的制度条款原文与文号，派单依据可追溯，不靠口头转述 |

> 本工具只做**管理侧差异归因**，不产出诊断或治疗建议，不自动认定违规，不生成考核扣款建议。

## 能力要点

- **一条命令出清单**：清算反馈文件（xlsx / csv）放进去，直接产出带依据的差异清单 CSV，Excel 双击可打开。
- **每条差异自带三处出处**：结算清单原始行（含行号）、院内成本表对应行（含凭证号与科目分项）、
  制度条款原文（含文号与条款号），点得回原文，不靠「我记得是第三页第二条」。
- **判不了的明说判不了**：期间与批次反馈粒度对不上、费用分项缺列、成本侧没出账的条目一律标「待核实」，
  并写清还缺什么证据，绝不静默取一个数凑出结论。
- **脏数据不丢行**：GB18030 编码、多表头、合并单元格、缺列截断、超长备注、脏行都能读进来，
  跳过哪一行、缺哪一列都带行号留痕。
- **两种投放形态判定一致**：同一份数据以 xlsx 或 GB18030 csv 投放，结论逐字段相同（内部结构归一后再判定）。

## 快速开始

### 依赖

- Python 3.11（开发与验证使用 CPython 3.11.15）
- 依赖见 `requirements.txt`：openpyxl（读清算反馈 xlsx）、httpx（正式接口与回写）、SQLAlchemy + asyncpg（HRP 只读视图）、PySide6（桌面壳）
- 无需数据库即可跑通本机文件口径分析；接院内只读视图需 PostgreSQL 只读账号

### 安装

```bash
cd settlement-impact-analysis

# 方式一：虚拟环境 + 可编辑安装（推荐，命令行入口可直接用）
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 方式二：不安装，用 PYTHONPATH 直接跑
export PYTHONPATH=src
```

### 配置

凭据一律从环境变量读，缺失即报错，不静默用默认值；`.env.example` 只给键名与默认值。

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `HRP_DB_HOST` / `HRP_DB_PORT` / `HRP_DB_USER` / `HRP_DB_PASSWORD` / `HRP_DB_NAME` | 空 / `5432` / 空 / 空 / 空 | HRP 成本侧只读视图凭据（postgresql+asyncpg，SELECT-only） |
| `COLLAB_BASE_URL` / `COLLAB_TOKEN` | 空 | 协作平台待办回写地址与令牌（出站写路径） |
| `MODEL_BASE_URL` / `MODEL_API_KEY` / `MODEL_NAME` / `MODEL_TIMEOUT` / `MODEL_MAX_RETRIES` | 空 / 空 / 空 / `60` / `3` | 院内 OpenAI-compatible 模型端点 |
| `SETTLEMENT_INBOX` | `watch/settlement-inbox` | 清算反馈投递目录（相对项目根） |
| `FEE_RECONCILE_TOLERANCE` | `0.01` | 金额勾稽容差（元）。**经验推断项**，待目标统筹区清单版本确认后复核 |

### 构建与验证

```bash
# 跑本轮竖切测试：真实形态样例 → 带三处依据锚点的判定 → 落盘清单
PYTHONPATH=src python3.11 -m pytest tests/test_vertical_slice.py -q

# 重新生成样例批次（可重跑、完全离线）
PYTHONPATH=src python3.11 scripts/make_sample_batch.py
```

### 主命令速查

```bash
# 分析一个清算反馈批次，产出差异清单
python3.11 -m settlement_impact.cli analyze \
  --input tests/samples/settlement_feedback_sample.xlsx \
  --cost  tests/samples/cost_side_hrp_export.csv \
  --out   out/verdicts.csv

# 同一份数据换成 GB18030 csv 投放，结论相同
python3.11 -m settlement_impact.cli analyze \
  --input tests/samples/settlement_feedback_sample.csv \
  --cost  tests/samples/cost_side_hrp_export.csv \
  --out   out/verdicts.csv

# 指定探查维度（科室×期间 / 病组×收费项目 / 期间边界 / 全量逐行）
python3.11 -m settlement_impact.cli analyze --input <文件> --dimension 病组×收费项目

# 只取产物路径，供脚本串联
python3.11 -m settlement_impact.cli analyze --input <文件> --quiet
```

## 命令 / API / 配置说明

### 关键配置项

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `FEE_RECONCILE_TOLERANCE` | `0.01` | 14 类费用之和与金额合计的比较容差（元）。规则 R5 的依据强度为「经验推断」 |
| `SETTLEMENT_INBOX` | `watch/settlement-inbox` | 托盘监听的清算反馈投递目录；批次到达即处理，重复投递按文件指纹幂等 |
| `COLLAB_BASE_URL` | 空 | 协作平台根地址；回写路径为 `POST {COLLAB_BASE_URL}/api/v1/todos` |
| `COLLAB_TOKEN` | 空 | 协作平台访问令牌，走 `authorization: bearer` 头 |
| `MODEL_TIMEOUT` | `60` | 模型端点单次调用超时（秒）；超时后按降级策略处理，不推进业务状态 |

### CLI 子命令 / 接口端点

| 命令或路径 | 用途 | 关键参数 |
|------------|------|----------|
| `settlement-impact analyze` | 读一个清算反馈批次，产出带依据锚点的差异清单 | `--input` 必填；`--cost` 成本侧文件；`--out` 清单路径；`--rules` 启用的规则算子（默认 `R1,R5`）；`--dimension` 探查维度；`--quiet` 只输出路径 |
| `POST {COLLAB_BASE_URL}/api/v1/todos` | 协作平台待办写入（本轮唯一的出站写路径） | `authorization: bearer $COLLAB_TOKEN`；`Idempotency-Key: sha256(期间\|科室\|差异类型\|依据锚点)`；载荷字段 `todo_id / title / body / assignee / due_date / source_ref` |
| HRP 只读视图（postgresql+asyncpg） | 取院内成本侧分项 | 凭据取自 `HRP_DB_*`；仅允许 SELECT，多语句与非 SELECT 硬拒绝 |
| 院内 OpenAI-compatible 端点 | 归因候选与裁决结论生成 | `MODEL_BASE_URL` + `MODEL_API_KEY` + `MODEL_NAME`；结构化输出经鲁棒 JSON 入口解析 |

### 错误与降级

| 场景 | 表现 | 处理方式 |
|------|------|----------|
| 清算反馈文件编码不是 UTF-8 | `GB18030` / `UTF-8` 探测 | 自动探测并记录实际采用编码；探测失败按候选编码重试，不静默替换字符 |
| 行被截断，费用分项缺列 | 该行判「待核实」，勾稽不可判 | 记 `MISSING_COLUMN` 并带原始行号；不补默认值、不猜金额 |
| 金额或日期无法解析为数值 | 保留原始字符串 | 记 `COERCION_FAILED` 并带列名与原始值；该行不据此出结论 |
| 关键标识为空（脏行） | 该行跳过 | 记 `DIRTY_ROW_SKIPPED` 并带原始行号；数据不删除，可回原表查 |
| 期间键或反馈粒度与批次元数据不一致 | 该行判「待核实」 | 写明依据条款；不并入本期差异结论 |
| 院内成本侧无对应数据 | 该条缺「院内成本表对应行」锚点 | 写进缺口说明；不猜成本，不默认差异为零 |
| 依据锚点数少于 1 | 拒判不出结论 | 记 `MISSING_BASIS`，该条落「待核实」 |
| 只读视图连不上 / 字段改名 / 无权限 / 编码错 | 本批相关差异标「待核实（缺数据）」 | 记 `DB_UNREACHABLE` / `COLUMN_RENAMED` / `DB_NO_PERMISSION` / `DECODE_ERROR`；不猜成本 |
| 模型端点超时 / 5xx / 4xx / 输出不可解析 | 降级 | 5xx 指数退避重试有上限；4xx 不重试；输出不可解析标「待核实（模型输出不可解析）」；任何降级都不推进业务状态 |

### 对接现有系统

| 方向 | 对端系统 | 协议 | 读/写 | 凭据来源 |
|------|----------|------|--------|----------|
| 入站 | 医保办清算反馈导出 | 文件投递（xlsx / csv，GB18030） | 读 | 无需凭据（文件投递目录） |
| 入站 | 院内 HRP 成本视图 | postgresql+asyncpg，SELECT-only 强校验 | 读 | `HRP_DB_HOST/PORT/USER/PASSWORD/NAME` |
| 入站 | 院内厂商结算/成本接口 | HTTP（+ HL7 v2 ORU^R01 回执解析） | 读 | `MODEL_*` 同级配置面，厂商凭据独立配置 |
| 出站 | 协作平台待办 | HTTP `POST /api/v1/todos` | 写 | `COLLAB_BASE_URL` + `COLLAB_TOKEN` |
| 出站 | 院内模型端点 | OpenAI-compatible | 读（生成） | `MODEL_BASE_URL` + `MODEL_API_KEY` |

脱敏替身只出现在测试数据层（`tests/samples/`）；正式接口规范、字段约束与凭据位均按实际协议实现。

## 典型场景

### 场景 1：医保办结算专员 —— 月结后跑一次清算差异归因

1. 医保局把本期清算反馈导出文件放进 `watch/settlement-inbox/<期间>/`（或直接指定路径）。
2. 跑一次分析命令，得到按科室分组的差异清单。
3. 逐条打开清单：看勾稽差额、看三处依据、把「待核实」条目分给对应科室补材料。

```bash
# 结算专员：跑一次，看摘要
python3.11 -m settlement_impact.cli analyze \
  --input watch/settlement-inbox/2026Q1/settlement_feedback_2026Q1.xlsx \
  --out out/verdicts_2026Q1.csv

# 按差异类型筛出要复核的行，贴进经营分析会材料
python3.11 - <<'PY'
import csv
rows = [r for r in csv.DictReader(open("out/verdicts_2026Q1.csv", encoding="utf-8-sig"))
        if r["判定"] != "可判定-一致"]
print(len(rows), "条待处理")
PY
```

### 场景 2：财务成本岗 —— 复核成本侧口径

1. 拿差异清单里「院内成本表对应行」这一栏：会计科目分项、成本凭证号、小计都在锚点里。
2. 按凭证号回 HRP 查原始成本单据，确认归集口径与医保清单分项的差异属于正常口径差还是漏项。
3. 把确认结论写回待核实条目。

```bash
# 看某条差异的成本侧锚点原文
python3.11 - <<'PY'
import csv
for r in csv.DictReader(open("out/verdicts.csv", encoding="utf-8-sig")):
    if r["判定"] == "可判定-差异":
        print(r["科别"], r["结算清单流水号"], "勾稽差", r["勾稽差额"], "差额", r["差额"])
        print(r["依据摘要"])
        break
PY
```

### 场景 3：运营分析岗 —— 取经营分析会材料

1. 从清单里取「可判定-差异」与「待核实」两段，分开呈现。
2. 附上依据摘要（行号 + 条款号 + 文号），会上有人追问就能当场点回原文。

```bash
# 导出会议用清单（已确认 / 待核实分列）
python3.11 - <<'PY'
import csv
rows = list(csv.DictReader(open("out/verdicts.csv", encoding="utf-8-sig")))
for label, want in (("已确认差异", "可判定-差异"), ("待核实", "待核实")):
    picked = [r for r in rows if r["判定"] == want]
    with open(f"out/meeting_{want}.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0].keys())
        w.writeheader(); w.writerows(picked)
    print(label, len(picked), "条")
PY
```

## 输出样例

### 差异清单（out/verdicts.csv）

UTF-8 BOM 编码，Excel 双击可打开；列序固定，下游表格不会对不上。摘录（脱敏样例）：

```csv
结算清单流水号,结算期间,科别,病组码,金额合计,费用分项合计,勾稽差额,院内成本额,差额,差异类型,判定,分流,依据规则,依据文件,依据文号,依据条款,依据强度,依据原文,依据摘要,缺口说明
LIST-EXAMPLE-0002,2026Q1,心血管内科,CV13,17270.00,17390.00,-120.00,17310.00,40.00,清单费用勾稽不符,可判定-差异,可判定,R5,domain/dictionaries/医保结算清单字段规范.md,医保办发〔2021〕34号,§1 医疗收费信息分区,inferred,……14 类费用（床位/诊察/检查/化验/治疗/手术/护理/卫生材料/西药/中药饮片/中成药/一般诊疗/挂号/其他）……,结算清单原始行（settlement_feedback_sample.xlsx 第6行）｜院内成本表对应行（cost_side_hrp_export.csv 第22-31行）｜制度条款原文（医保办发〔2021〕34号《医疗保障基金结算清单字段规范》 §1 医疗收费信息分区）,勾稽式与容差为经验推断，待目标统筹区执行的清单版本确认后复核
```

### 终端运行摘要

```text
批次：settlement_feedback_sample.xlsx
  结算期间 2026Q1｜反馈粒度 按季｜统筹区 示例统筹区
  编码 xlsx(utf-8 xml)｜表头第 4 行｜读入 7 行
  探查：维度=科室×期间｜过滤=无｜目标=清算反馈文件｜期望产出=逐行勾稽差异清单
判定计数：
  可判定-一致：4 条
  可判定-差异：1 条
  待核实：2 条
  差异：心血管内科 LIST-EXAMPLE-0002 勾稽差额 -120.00｜依据 结算清单原始行·第6行｜院内成本表对应行·第22-31行｜制度条款原文·§1 医疗收费信息分区
问题码统计：
  DIRTY_ROW_SKIPPED：1 条
  MISSING_COLUMN：1 条
差异清单：out/verdicts.csv
```

### 样例数据（tests/samples/）

| 文件 | 形态 | 覆盖的现场坑 |
|------|------|--------------|
| `settlement_feedback_sample.xlsx` | 清算反馈导出 | 多表头（4 行表头）、科别列合并单元格、脏行、行被截断的缺列行、超长备注字段、生僻字医师名 |
| `settlement_feedback_sample.csv` | 同源 CSV | GB18030 编码；与 xlsx 判定逐字段一致 |
| `cost_side_hrp_export.csv` | 院内成本侧导出 | 按会计科目分项 + 成本凭证号；某病组本期未出账（对应缺失成本锚点路径） |

## 概念 / 实测对照

### 视觉目标

`docs/concepts/visual-target.md` 是本产品的结构化视觉目标卡：三个状态（起始态 / 首个可用瞬间 / 成形态）、
配色与信息层级、动效三处时长与七态清单，以及「必须可达的约束」（只用现有依赖真能做出来的元素）。

**本环境不具备图像生成能力，因此 `docs/concepts/` 只放结构化目标卡，不放占位图、不伪造概念图。**

### 实测证据

以下均为 `QT_QPA_PLATFORM=offscreen` 下真实启动主窗口、用 `QWidget.grab()` 抓到的运行界面，
由 `scripts/capture_screenshots.py` 采集，非设计稿或示意图。

![主屏满数据（1440×900）：摘要条四数 + 差异清单主角 + 依据三栏](docs/screenshots/main-full-1440x900.png)

![选中差异行：三栏填入结算清单行 / 院内成本行 / 制度条款，发言抽屉展开裁决](docs/screenshots/main-evidence-1440x900.png)

![空态：投递目录无批次时给出下一步动作](docs/screenshots/main-empty-1440x900.png)

![错态：只读视图连不上时写清失败步骤、影响条目与未推进状态](docs/screenshots/main-error-1440x900.png)

![加载态：分析员受控探查中显示阶段进度，不冻结界面、不显示假数据](docs/screenshots/main-loading-1440x900.png)

![1024×768 视口：布局不塌、内容不裁切](docs/screenshots/main-viewport-1024x768.png)

![768×1024 竖屏视口：三档宽度中的窄屏验证](docs/screenshots/main-viewport-768x1024.png)

![主屏骨架令牌样张：控件状态与焦点环](docs/screenshots/theme-specimen-01-controls.png)

截图采集前置条件：金标准回归全绿（precision 1.0000 / recall 1.0000 / 拒判率 0.3167）。
采集脚本内置断言，副标题未接线、选中行未联动三栏或抽屉未展开时会直接失败，不产出冒充实测的图。

> **诚实标注**：视觉目标（`docs/concepts/`）是**设计意图**，实测截图（`docs/screenshots/`）是**真实运行结果**，
> 两者在视觉上必然有差距。本项目不生成「事后效果图」来抹平差距，README 不声称两者完全一致。

## 架构与数据流

```
  清算反馈文件                        院内成本侧                    制度条款
  watch/settlement-inbox/             HRP 只读视图                 院内制度投递目录
  xlsx / csv（GB18030）               postgresql+asyncpg           CSV / PDF
        │                                    │                          │
        │ 文件适配器                          │ 只读视图适配器             │ 条款索引
        │ 编码探测·多表头·合并单元格           │ SELECT-only 强校验         │ 条款号+文号+原文
        │ 缺列·脏行·超长字段                │ 失败路径四类                │
        ▼                                    ▼                          │
   ┌───────────────────────────────────────────────────────────────────┐ │
   │  统一内部结构：SettlementRow / CostRow / PolicyClause              │ │
   └───────────────────────────────────────────────────────────────────┘ │
        │                                    │                          │
        └──────────────┬─────────────────────┴──────────────────────────┘
                       ▼
              ┌────────────────────┐        受控探查：计划先校验再执行
              │  受控只读探查       │        撑不住 → 换维度重查
              │  科室×期间 盘点     │        再撑不住 → 降级确定性默认计划
              └─────────┬──────────┘
                        ▼
              ┌────────────────────┐   R1 期间对齐 / R5 费用勾稽（各带依据）
              │  规则算子 + 判定内核 │   四值判定：差异 / 一致 / 待核实 / 应排除
              └─────────┬──────────┘
                        ▼
              ┌────────────────────┐   依据不足（<1 锚点）→ 拒判不出结论
              │  三处依据锚点装配   │   结算清单原始行 ↔ 院内成本表对应行 ↔ 制度条款原文
              └─────────┬──────────┘
                        ▼
              ┌────────────────────┐   人工逐条确认 → 状态推进 → 幂等回写
              │  差异清单 + 材料    │   out/verdicts.csv / 经营分析会材料
              └────────────────────┘
```

### 关键不变量

- **依据不足不出结论**：任何一条差异至少要绑定一处依据锚点，否则按 R2 拒判，标「待核实」不落结论。
- **待核实优先于差异**：一行若存在待核实的缺口（期间对不齐、费用分项缺列、成本侧没出账），
  即使同时勾稽出差额，也先交人工核实，不拿待核实的差异充数。
- **不静默改数据**：读不到、解析不了、缺列、脏行都带错误码与行号留痕；解析失败保留原始字符串，
  绝不补默认值、绝不改写原值。
- **幂等键唯一**：同一笔差异的幂等键 = sha256(期间|科室|差异类型|依据锚点)，重复投递同一批次不重复产出差异。
- **模型不推进状态**：归因候选与裁决结论最多把条目推进到「待核实」，任何外发回写必须人工确认。

## 安全与合规边界

- 只做**管理侧差异归因**：不产出诊断或治疗建议，不自动认定违规，不生成考核扣款 / 绩效挂钩建议
  （依据：医保办发〔2024〕二（一）——医疗机构不得将病组（病种）支付标准作为限额对医务人员进行考核
  或与绩效分配指标挂钩；出站载荷白名单护栏已落地，命中字段直接拒发并记 `GUARD_BLOCKED`）。
- **不落患者可识别明细**：清算反馈只取科室级聚合字段；样例与金标准中患者相关标识一律占位。
- **只读双保险**：HRP 侧只用只读账号，且执行前过 SELECT-only 校验（非 SELECT、多语句、注释绕过一律拒绝）。
- **数据不出本机与院内端点**：只消费院内数据，不向医保局系统发请求；模型端点为院内自建。

## 验收与自检

| 验收项 | 命令 | 期望结果 |
|--------|------|----------|
| 竖切端到端跑通 | `PYTHONPATH=src python3.11 -m settlement_impact.cli analyze --input tests/samples/settlement_feedback_sample.xlsx --cost tests/samples/cost_side_hrp_export.csv --out out/verdicts.csv` | 退出码 0；`out/verdicts.csv` 落盘，含 ≥1 行带依据锚点的判定 |
| 竖切测试全绿 | `PYTHONPATH=src python3.11 -m pytest tests/test_vertical_slice.py -q` | 全部用例通过（首条差异三锚点齐备、脏行/缺列带行号、两种投放形态判定一致、导出字节稳定） |
| 样例可重跑 | `PYTHONPATH=src python3.11 scripts/make_sample_batch.py` | 重新生成三份样例文件，离线可跑 |
| GB18030 编码识别 | 同上 analyze 命令换成 `--input tests/samples/settlement_feedback_sample.csv` | 摘要显示 `编码 gb18030`，判定与 xlsx 一致 |
| 关注区块完整 | `test -f qrcode.jpg && grep -q '## 关注我们' README.md && grep -q 'qrcode.jpg' README.md` | 全部成功 |
| 界面与令牌机检 | `python3 ../cf_ui_ref.py --audit settlement-impact-analysis` | 0 error（`PX_FONT_SIZE` 为 Web 规则误用于 Qt QSS，已在 `docs/DESIGN.md` 写明取舍） |
| 全量回归 | `PYTHONPATH=src python3.11 -m pytest tests/ -q` | 全部用例通过（含金标准、适配层 conformance、状态机审计、网关、报告、写回、UI 联动） |
| 金标准混淆矩阵 | `PYTHONPATH=src python3.11 -m pytest tests/test_gold_matrix.py -q` | precision ≥ 0.90、recall ≥ 0.85、拒判率 ∈ [0.20, 0.45]；实测 1.0000 / 1.0000 / 0.3167 全通过，结论落 `reports/gold-matrix.*` |
| 规模 benchmark | `PYTHONPATH=src python3.11 scripts/run_benchmark.py` | 3 批 ≥800 行压力集跑通，`reports/benchmark.md` 落盘；压力集不参与准确率判定 |
| 截图采集 | `QT_QPA_PLATFORM=offscreen PYTHONPATH=src python3.11 scripts/capture_screenshots.py` | 四态 + 三视口共 8 张真跑截图落盘；断言副标题、三栏联动、抽屉展开通过 |
| 一键复现 | `bash scripts/verify_workflow.sh` | 建虚拟环境 → 装依赖 → 放样例 → 分析 → 导出 → 断言产物 ≥1 条，失败即非零退出 |

## 项目结构

```text
settlement-impact-analysis/
├── README.md                    # 本文件：面向医保办 / 财务 / 运营的产品说明
├── qrcode.jpg                   # 关注区块配图
├── requirements.txt             # 运行依赖（openpyxl / httpx / SQLAlchemy / asyncpg / PySide6）
├── pyproject.toml               # 打包与 pytest 配置（src 布局，pythonpath=src）
├── .env.example                 # 配置样例：只给键名与默认值，不落真实凭据
├── .gitignore                   # 排除运行时数据与凭据，保留 qrcode.jpg
├── design-system/
│   ├── tokens.json              # 唯一令牌真源（color/font/space/radius/shadow/duration/...）
│   ├── theme.qss                # 令牌编译产物：Qt 主样式表（≥10 类控件 + 焦点环 + 七态）
│   ├── tokens.css               # 同一令牌的 CSS 镜像（导出 HTML 材料复用）
│   ├── MASTER.md                # 设计系统说明与令牌改写清单
│   └── generator-recommendation.md  # 生成器原始建议留痕（已被基线改写覆盖）
├── icons/                       # Lucide SVG 图标（tray/refresh/export/expand/confirm 等）
├── src/settlement_impact/
│   ├── cli.py                   # 命令行入口：analyze 子命令与终端摘要
│   ├── config.py                # 唯一环境变量读取处：HRP / 协作 / 模型配置 + 缺配置 doctor
│   ├── analysis.py              # 分析主路径：探查 → 规则判定 → 锚点装配
│   ├── canonical.py             # 统一内部结构：SettlementRow / CostRow / PolicyClause / 锚点 / 依据
│   ├── errors.py                # 错误码字典与问题记录（带行号）
│   ├── export.py                # 差异清单 CSV 导出（竖切产物）
│   ├── export_contract.py       # 固定 12 列导出契约 + 字节一致性校验
│   ├── observability.py         # 结构化 JSON 日志 + 错误码字典 + 运行摘要
│   ├── adapters/                # 三种取数形态归一到同一内部结构
│   │   ├── canonical.py         # 内部结构 re-export（避免第二真源）
│   │   ├── file_settlement.py   # 取数①：文件投递（xlsx/csv，GB18030、多表头、合并单元格）
│   │   ├── db_hrp.py            # 取数②：HRP 只读视图（asyncpg + 四类失败路径）
│   │   ├── sql_guard.py         # SELECT-only 强校验：拒多语句 / 注释绕过 / 写操作
│   │   ├── api_vendor.py        # 取数③：厂商 REST 分页 + HL7 v2 ORU^R01 解析
│   │   ├── fingerprint.py       # 文件指纹（size, mtime, sha256）+ 重复投递短路
│   │   ├── conformance.py       # 三形态归一后逐字段对拍（含 Mapping 子字段定位）
│   │   └── cost_side.py         # 成本侧本地导出快照（竖切期形态）
│   ├── core/
│   │   ├── verdict.py           # 四值判定 + 三分流 + 规则算子框架
│   │   ├── rules.py             # 规则算子 R1/R3/R4/R5/R6/R7/R8
│   │   ├── anchors.py           # 三处行级依据锚点装配 + R2 依据计数门
│   │   ├── probe.py             # 受控只读探查：维度过滤 + 降级默认计划
│   │   ├── probe_plan.py        # 探查计划结构 + 输入校验（PROBE_PLAN_INVALID）
│   │   ├── reflection.py        # 反思换维度重查 + 字典驱动确定性降级
│   │   ├── statemachine.py      # 状态机：未核对→待核实→已确认/已排除→已回写
│   │   ├── idempotency.py       # 幂等键 sha256(期间|科室|差异类型|依据锚点)
│   │   ├── attribution.py       # 竞争性归因候选 + 排序 + 待核实分流
│   │   ├── degrade.py           # 四段降级（探查/论坛/JSON/缺数据）不推进状态
│   │   ├── payload_guard.py     # R6 出站载荷字段白名单护栏
│   │   ├── cleaning.py          # 脏数据清洗：编码探测 / 合并展开 / 行数守恒
│   │   ├── resume.py            # 条目级进度 + resume / replay 幂等重放
│   │   ├── audit.py             # 审计链写入（who/when/from→to/依据/模型元数据）
│   │   └── eval_harness.py      # 金标准混淆矩阵计算（precision/recall/拒判率）
│   ├── analysts/                # 三口径分析员：财务 / 临床 / 制度（50 条护栏）
│   │   ├── base.py              # AnalysisNote 模型 + 分桶去重压缩
│   │   ├── financial.py         # 财务口径：HRP 成本视图立场
│   │   ├── clinical.py          # 临床口径：病组与结算立场
│   │   ├── policy.py            # 制度口径：院内医保管理办法立场
│   │   └── orchestrator.py      # 并行编排三分析员
│   ├── forum/                   # 论坛裁决：发言缓冲阈值 5 + 主持人 + 纯监控降级
│   │   ├── buffer.py            # 每 5 条发言触发一次裁决
│   │   └── moderator.py         # 收敛结论或分歧点，主持不可达不假装收敛
│   ├── gateway/                 # 单一 ModelGateway + 鲁棒 JSON 唯一入口
│   │   ├── client.py            # OpenAI-compatible 调用 + 超时/5xx 退避，4xx 不重试
│   │   ├── robust_json.py       # 本地修复 → json_repair → 模型兜底 → 不可解析拒判
│   │   ├── schemas.py           # 探查 / 归因 / 裁决三套 JSON Schema
│   │   └── audit.py             # 调用审计元数据（model/请求 id/耗时/token/重试/降级档）
│   ├── dictionaries/            # 院权威数据源
│   │   ├── schema.py            # 字典条目模型（科别↔编码 / 费用↔科目）
│   │   ├── loader.py            # 列名漂移加载 + 未识别列显式列出
│   │   ├── resolver.py          # 桥接解析：一对多/多对一返回 AMBIGUOUS，不静默取一
│   │   ├── baseline.py          # DRG/DIP 分组基准表 + grouping_version 比对
│   │   ├── policy_seed.py       # 制度条款种子（条款号 + 文号 + 原文 + 适用范围）
│   │   ├── policy_index.py      # 制度文件 → 条款索引 + POLICY_PARSE_FAILED
│   │   └── unmatched.py         # 未匹配清单导出 + 院内回填 + 重解析
│   ├── store/                   # SQLite 持久化：状态与审计同事务
│   │   ├── schema.sql           # 六类表：batches/differences/anchors/transitions/audit_log/model_calls
│   │   └── dao.py               # 数据访问：状态流转与审计同事务写入
│   ├── report/                  # 经营分析会材料装订
│   │   ├── template_parser.py   # 章节队列 slug/order/depth，正则防 ReDoS
│   │   ├── ir.py                # IR 结构校验：每章必备标题/锚点/状态标签
│   │   └── renderer.py          # IR → HTML（表格主角，令牌变量）+ 锚点回跳
│   ├── writeback/               # 唯一出站写路径
│   │   ├── client.py            # 待办幂等回写 + 人工确认门 + Idempotency-Key
│   │   └── outbox.py            # 出站箱 + 5xx 退避重投 + 回执态 + 巡检清单
│   └── ui/                      # PySide6 桌面壳
│       ├── theme.py             # 令牌加载 + QSS 编译 + 动效降级开关
│       ├── icons.py             # Lucide SVG 按令牌取色渲染成 QIcon
│       ├── skeleton.py          # 主屏骨架与七态状态位容器
│       ├── main_window.py       # 主窗口装配：摘要/清单/三栏/抽屉/主按钮/配置提示
│       ├── models.py            # QAbstractTableModel：排序/分页(200)/CSV 导出
│       ├── summary_bar.py       # 摘要条四数统计
│       ├── evidence_panel.py    # 依据三栏填充（结算行/成本行/条款）
│       ├── speech_drawer.py     # 发言抽屉填充 + 裁决标签
│       ├── actions.py           # 主按钮启用态（仅已确认条目 >0）
│       ├── tray.py              # 托盘常驻 + 待核实角标 + 右键菜单
│       └── watcher.py           # 投递目录监听 + 文件指纹幂等
├── scripts/
│   ├── verify_workflow.sh       # 一键复现：安装→样例→分析→导出→断言
│   ├── make_sample_batch.py     # 竖切样例生成器（离线、脱敏）
│   ├── make_adapter_samples.py  # 适配层多形态样例生成器
│   ├── make_gold.py             # 金标准夹具生成脚本（期望判定人工设定）
│   ├── make_stress_batch.py     # 固定种子压力集生成器（只进 tests/stress/）
│   ├── fetch_grouping_baseline.py  # 分组基准表拉取（断网走缓存或标注降级来源）
│   ├── fetch_icons.py           # 图标拉取（锁版本 + 完整性校验）
│   ├── render_theme_specimen.py # 令牌层真实 Qt 渲染样张
│   ├── render_skeleton_specimen.py  # 骨架真实 Qt 渲染样张
│   ├── capture_screenshots.py   # 四态 + 三视口真实运行截图采集
│   └── run_benchmark.py         # 规模 benchmark + 人工 VLOOKUP 基线对照
├── tests/
│   ├── gold/                    # 人工标注 60 例 + 官方案例 28 例（金标准，不参与造数）
│   ├── cases/                   # 官方案例原始 JSON（清单质控/DRG-MDC/违规审查）
│   ├── samples/                 # 脱敏样例数据层（不是最终对接方式）
│   ├── fixtures/                # 字典与制度样例夹具
│   ├── stress/                  # 压力集（只做规模验证，不得声称准确率）
│   ├── README.md                # 测试分层说明：gold 判准确，stress 判规模
│   └── test_*.py                # 全量回归用例（适配/判定/审计/网关/报告/写回/UI）
├── docs/
│   ├── concepts/visual-target.md  # 结构化视觉目标卡（无图像能力，不放占位图）
│   ├── DESIGN.md                # 设计系统说明：令牌/七态/焦点环/动效/取舍
│   └── screenshots/             # 真实运行截图（四态 + 三视口 + 令牌/骨架样张）
├── reports/
│   ├── gold-matrix.json         # 混淆矩阵机读结论（判得对的唯一证据）
│   ├── gold-matrix.md           # 混淆矩阵 + 误判清单 + 规则依据留痕
│   └── benchmark.md             # 规模与人工基线对照（实测值，非估计）
└── out/                         # 差异清单产物目录（运行生成，不入库）
```

## License

MIT

---

## 关注我们

欢迎扫码关注公众号，获取项目更新与交流加群：

![关注我们](qrcode.jpg)