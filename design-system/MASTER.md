# Design System Master File — 医保清算科室影响分析系统

> **令牌真源：`design-system/tokens.json`。** 本文件解释「为什么这么定」与「哪些规则不能破」，
> 具体取值一律以 `tokens.json` 为准；`theme.qss` 与 `tokens.css` 是它的编译产物，
> 由 `src/settlement_impact/ui/theme.py` 生成，**不要手改**。
>
> 改完令牌后重新编译：
>
> ```bash
> PYTHONPATH=src python3 -c "from settlement_impact.ui import theme; theme.write_qss(); theme.write_tokens_css()"
> ```

---

**Project:** 医保清算科室影响分析系统
**Stack:** PySide6（桌面常驻小工具，托盘 + 主窗口）
**Style:** Data-Dense Dashboard（数据密集型工作台）
**Baseline:** `uis/UI_BASELINE.md`（冲突时以基线为准）
**Density:** 7/10（核查类产品：表格为主角，单位面积信息量高）

---

## Global Rules

### 1. 令牌先行

颜色、字号、间距、圆角、阴影、动效时长全部以令牌定义。代码与样式表里除 `0`、`1px`、
`100%` 外不得出现裸值。

- 令牌文件：`design-system/tokens.json`（唯一事实来源）
- 编译产物：`design-system/theme.qss`（Qt 主样式表）、`design-system/tokens.css`（导出的 HTML 材料复用）
- 加载入口：`settlement_impact.ui.theme.apply_theme(app)`

### 2. 一屏一个主角

主屏的主角是**差异清单表**：结算专员一眼看完本期哪几个科室差多少钱、差在哪。
右侧「依据三栏」（结算清单原始行 / 院内成本表对应行 / 制度条款原文）是配角，
左下「发言抽屉」是配角，右下只有**一个**主按钮「确认并回写待办」。
出现两个同权重按钮即视为未设计。

### 3. 七态齐备

默认、悬停、按下、焦点可见、禁用、加载、空与错——七态逐项落实在 `theme.qss` 里，
逐态清单见 `docs/DESIGN.md`。

---

## Color Palette

| 角色 | 令牌 | 值 | 用途 |
|------|------|----|------|
| 主色 | `color.primary` | `#1E40AF` | 主按钮、选中态、关键数字、焦点环 |
| 主色悬停 | `color.primary-hover` | `#1E3A8A` | 主按钮 hover |
| 主色按下 | `color.primary-pressed` | `#1B337F` | 主按钮按下 |
| 主色之上文字 | `color.on-primary` | `#FFFFFF` | 主按钮文字 |
| 强调色 | `color.accent` | `#D97706` | 金额异常高亮、待核实提示（全产品仅此一处用色） |
| 页面背景 | `color.background` | `#F8FAFC` | 主窗口底色 |
| 卡片底 | `color.surface` | `#FFFFFF` | 表格、面板、浮层 |
| 正文 | `color.foreground` | `#1A1F24` | 不用纯黑 |
| 次要文字 | `color.foreground-muted` | `#5B6670` | 说明、来源、时间 |
| 占位文字 | `color.foreground-placeholder` | `#98A2AC` | placeholder 与禁用态 |
| 分隔线 | `color.border` | `#E3E7EA` | 1px hairline |
| 表格悬停行 | `color.row-hover` | `#F1F5F9` | 行悬停 |
| 表格选中行 | `color.row-selected` | `#E8EFFC` | 选中行 |
| 焦点环 | `color.ring` | `#1E40AF` | `:focus` 2px 描边 |
| 正（已闭环/一致） | `color.success` | `#15803D` | 「可判定-一致」标签 |
| 警（待确认/待核实） | `color.warning` | `#B45309` | 「待核实」标签 |
| 错（必须处理） | `color.danger` | `#B91C1C` | 「可判定-差异」标签、错态 |
| 信息 | `color.info` | `#0E7490` | 说明、批次提示 |

**语义四色专用于状态，不得挪作装饰。** 状态同时带文字标签（色盲用户也要能分辨）：
`QLabel[status="diff"|"same"|"unverified"|"excluded"|"info"]`。

### Typography

- 中文正文栈：`font.family.sans` = `-apple-system, BlinkMacSystemFont, "PingFang SC",
  "HarmonyOS Sans SC", "Source Han Sans SC", "Microsoft YaHei", system-ui, sans-serif`
- Qt QSS 只接受单个族名，取 `font.family.sans-qt` = `PingFang SC`；
  运行时由 `resolve_font_family()` 在 `font.family.fallbacks` 里挑系统真实存在的族。
- 等宽栈 `font.family.mono`（`ui-monospace, "SF Mono", Menlo, Consolas, monospace`）只用于编码列与数字列。
- 字号阶梯（界面基数 14，不取 16）：`2xs 11 / xs 12 / sm 13 / base 14 / lg 16 / xl 20 / 2xl 26 / 3xl 32`
- 字重只用 `400 / 500 / 600`（`font.weight.regular|medium|semibold`）。
- 数值列等宽数字：`font.feature.numeric` = `tabular-nums`，Qt 侧由 `apply_numeric_feature()`
  映射到 `QFont` 的 `tnum` 特性。

### Spacing

8px 为主栅格，4px 为基数：`space.1 4 / 2 8 / 3 12 / 4 16 / 5 20 / 6 24 / 8 32 / 10 40`。

| 场景 | 令牌 | 值 |
|------|------|----|
| 表格标准行高 | `size.row` | 36px |
| 表格紧凑行高 | `size.row-compact` | 32px |
| 可点击行高 | `size.row-interactive` | 44px |
| 表头高 | `size.header` | 40px |
| 控件高（紧凑/标准/大） | `size.control-sm/md/lg` | 32 / 36 / 44px |
| 左侧栏宽 | `size.sidebar` | 240px |
| 内容最大宽 | `size.content-max` | 1280px |

### Radius & Shadow

圆角 `radius.sm 4 / md 6 / lg 10`；阴影三级 `shadow.1`（卡片）、`shadow.2`（浮层）、`shadow.3`（模态）。
Qt QSS 不支持 `box-shadow`，QSS 侧以 hairline 边框表达分层，`shadow.*` 供导出的 HTML 材料使用。

---

## Motion

四档时长令牌 `duration.1 120 / 2 180 / 3 240 / 4 320`（毫秒），缓动
`easing.enter cubic-bezier(.2,.8,.2,1)` / `easing.exit cubic-bezier(.4,0,1,1)` / `easing.inout ease-in-out`。

动效只落三处（外加一次路由切换），由 `theme.MOTION_LANDINGS` 声明：

| 落点 | 令牌 | 时长 | 场景 |
|------|------|------|------|
| `hover` | `duration.1` | 120ms | 表格行悬停高亮 |
| `expand` | `duration.3` | 240ms | 依据三栏展开 |
| `refresh` | `duration.2` | 180ms | 新批次刷新淡入 |
| `route` | `duration.4` | 320ms | 页签切换（留给后续页签场景） |

**降级**：Qt 端等价于 Web 端 `prefers-reduced-motion` 的开关是 `theme.set_motion_scale(0)`，
一次性把全部时长归零；开关状态存在 `theme.motion_scale()`。

---

## Component Specs（取值一律走令牌）

```css
/* 主按钮：一屏唯一 */
.btn-primary {
  background: var(--color-primary);
  color: var(--color-on-primary);
  border: 1px solid var(--color-primary);
  border-radius: var(--radius-md);
  font-weight: var(--font-weight-semibold);
}
.btn-primary:hover   { background: var(--color-primary-hover); }
.btn-primary:active { background: var(--color-primary-pressed); }
.btn-primary:focus-visible {
  outline: 2px solid var(--color-ring);
  outline-offset: 2px;
}

/* 表格：核查类产品的主角 */
.data-table {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  gridline-color: var(--color-divider);
}
.data-table tbody tr:hover    { background: var(--color-row-hover); }
.data-table tbody tr.selected { background: var(--color-row-selected); }
.data-table td.numeric        { text-align: right; font-variant-numeric: tabular-nums; }
```

Qt 侧对应关系：`.btn-primary` → `QPushButton[variant="primary"]`；
`.data-table` → `QTableView` + `QAbstractTableModel`；焦点态用 QSS 的 `:focus` 2px 描边等价实现。

---

## Anti-Patterns (Do NOT Use)

- 禁止 emoji 当图标：图标用 Lucide SVG（见任务 3 的 `icons/` 目录）
- 禁止在代码或样式表里写裸色值、裸字号（令牌之外的例外只有 `0`、`1px`、`100%`）
- 禁止 `outline: none` 了事：焦点环必须可见
- 禁止用动效掩盖慢：跑批超过 400ms 必须给反馈，超过 2s 给进度
- 禁止一屏两个同权重主按钮
- 禁止用颜色单独承载含义：状态必须同时有文字标签

---

## Pre-Delivery Checklist

- [ ] 令牌文件存在（`design-system/tokens.json`）
- [ ] `theme.qss` 覆盖十类以上控件，且由令牌编译而来
- [ ] 源码里没有裸色值与裸字号
- [ ] 没有 emoji 充当图标
- [ ] 每个可交互元素有焦点可见样式
- [ ] 表格数值列 tabular-nums（Qt 侧 `QFont` tnum 特性）
- [ ] 正文与按钮文字对比度 ≥ 4.5:1
- [ ] README 的「概念 / 实测对照」引用的是真实截图

机检：

```bash
python3 ../cf_ui_ref.py --audit .
```

---

## 溯源：生成器原始推荐与改写清单

本目录的令牌真源由以下命令生成初稿，再按 `uis/UI_BASELINE.md` 逐条改写：

```bash
python3 ../cf_ui_ref.py --design-system -p "医保清算科室影响分析系统" \
  --query "data dense dashboard healthcare" --stack pyqt --out .
```

生成器的原始推荐（含它建议的 Fira Code 技术感字体、单 destructive 语义色等）保留在
`design-system/generator-recommendation.md`，**仅作留痕，不作为令牌来源**；
它的初稿令牌已按基线改写后并入 `design-system/tokens.json`，初稿文件不另存，
避免出现第二个令牌源。

改写要点（生成器建议 → 本项目取值）：

| 项 | 生成器建议 | 本项目取值 | 依据 |
|----|------------|------------|------|
| 主色 | `#1E40AF` | `#1E40AF`（保留） | 任务锁定；饱和度 < 60%，只用于主按钮/选中态/焦点环 |
| 正文色 | `#1E3A8A` | `#1A1F24` | 基线第四节：不用纯黑、不用主色当正文色 |
| 语义色 | 仅 destructive | danger `#B91C1C` / warning `#B45309` / success `#15803D` / info `#0E7490` | 基线第四节语义四色；白底对比度均 ≥ 4.5:1 |
| 字体 | Fira Code + Fira Sans（需联网加载） | PingFang SC / HarmonyOS Sans / Source Han Sans / Microsoft YaHei 系统栈 | 基线第二节：院内网不出网，不引联网中文字体 |
| 字号 | 16px 起 | 11/12/13/14/16/20/26/32 | 基线第二节字号阶梯，界面基数 14px |
| 背景 | `#F8FAFC` | `#F8FAFC`（保留） | 与任务锁定值一致 |
| 圆角/阴影/动效 | 初稿多为空 | radius 4/6/10、shadow 1-3、duration 120/180/240/320 | 基线第五、六节 |

