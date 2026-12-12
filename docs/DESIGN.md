# 设计系统说明（docs/DESIGN.md）

> 令牌真源：`design-system/tokens.json`。`design-system/theme.qss` 与 `design-system/tokens.css`
> 是它的编译产物，由 `src/settlement_impact/ui/theme.py` 生成，**不要手改**。
> 硬约束：`uis/UI_BASELINE.md`。

---

## 一、令牌清单

### 1.1 色彩

| 组 | 令牌 | 值 | 用途 |
|----|------|----|------|
| 主色 | `color.primary` | `#1E40AF` | 主按钮、选中态、焦点环 |
| 主色 | `color.primary-hover` | `#1E3A8A` | 主按钮 hover |
| 主色 | `color.primary-pressed` | `#1B337F` | 主按钮按下 |
| 主色 | `color.on-primary` | `#FFFFFF` | 主色之上的文字 |
| 强调 | `color.accent` | `#D97706` | 金额异常高亮、待核实提示 |
| 强调 | `color.on-accent` | `#1A1F24` | 强调色之上的文字 |
| 中性 | `color.background` | `#F8FAFC` | 主窗口底色 |
| 中性 | `color.surface` | `#FFFFFF` | 表格 / 面板 / 浮层底色 |
| 中性 | `color.surface-muted` | `#F1F5F9` | 表头、禁用底、骨架屏 |
| 中性 | `color.foreground` | `#1A1F24` | 正文 |
| 中性 | `color.foreground-muted` | `#5B6670` | 次要文字、说明 |
| 中性 | `color.foreground-placeholder` | `#98A2AC` | 占位与禁用态文字 |
| 中性 | `color.border` | `#E3E7EA` | 1px 分隔线 |
| 中性 | `color.divider` | `#EDF1F4` | 表格网格线 |
| 中性 | `color.row-hover` | `#F1F5F9` | 行悬停 |
| 中性 | `color.row-selected` | `#E8EFFC` | 选中行 |
| 中性 | `color.ring` | `#1E40AF` | 焦点环 |
| 中性 | `color.skeleton` | `#E9EEF3` | 加载骨架行 |
| 中性 | `color.overlay` | `rgba(15,23,42,0.45)` | 模态遮罩 |
| 语义 | `color.success` | `#15803D` | 可判定-一致 / 已闭环 |
| 语义 | `color.warning` | `#B45309` | 待核实 / 待人工确认 |
| 语义 | `color.danger` | `#B91C1C` | 可判定-差异 / 失败 / 错态 |
| 语义 | `color.info` | `#0E7490` | 批次与说明提示 |
| 语义 | `color.*-surface` | 各语义色的浅底 | 状态标签底色 |

### 1.2 字体与字号

| 令牌 | 值 | 用途 |
|------|----|------|
| `font.family.sans` | `-apple-system, BlinkMacSystemFont, "PingFang SC", "HarmonyOS Sans SC", "Source Han Sans SC", "Microsoft YaHei", system-ui, sans-serif` | HTML 材料正文栈 |
| `font.family.sans-qt` | `PingFang SC` | QSS 用的单一族名（Qt 不接受逗号族栈） |
| `font.family.mono` / `mono-qt` | `ui-monospace, "SF Mono", Menlo, Consolas, monospace` / `Menlo` | 编码列与数字列 |
| `font.family.fallbacks` | `PingFang SC / HarmonyOS Sans SC / Source Han Sans SC / Microsoft YaHei / Heiti SC / Noto Sans CJK SC / Sans Serif` | 运行时按系统实际安装的族挑第一个 |
| `font.size.2xs / xs / sm / base / lg / xl / 2xl / 3xl` | `11 / 12 / 13 / 14 / 16 / 20 / 26 / 32` px | 轴标签 / 表头 / 表格正文 / 正文 / 区块标题 / 小节标题 / 主标题 / 概览数字 |
| `font.weight.regular / medium / semibold` | `400 / 500 / 600` | 正文 / 控件 / 标题（不使用 700，中文会糊） |
| `font.line-height.title / body / table / numeric` | `1.25 / 1.5 / 1.35 / 1.1` | 行高 |
| `font.feature.numeric` | `tabular-nums` | 数值列等宽数字（Qt 侧映射 `QFont` 的 `tnum`） |

### 1.3 间距 / 圆角 / 阴影 / 尺寸

| 组 | 令牌 | 值 |
|----|------|----|
| 间距 | `space.1 … space.10` | `4 / 8 / 12 / 16 / 20 / 24 / 32 / 40` px（8px 主栅格，4px 基数） |
| 圆角 | `radius.sm / md / lg` | `4 / 6 / 10` px |
| 阴影 | `shadow.1 / 2 / 3` | 卡片 / 浮层 / 模态，三级封顶 |
| 控件高 | `size.control-sm / md / lg` | `32 / 36 / 44` px |
| 行高 | `size.row-compact / row / row-interactive` | `32 / 36 / 44` px |
| 表头高 | `size.header` | `40` px |
| 图标 | `size.icon-sm / icon / icon-lg` | `14 / 16 / 20` px |

### 1.4 动效

| 令牌 | 值 | 用途 |
|------|----|------|
| `duration.1` | `120ms` | 按钮、勾选、行悬停 |
| `duration.2` | `180ms` | 悬停、展开、提示 |
| `duration.3` | `240ms` | 面板、抽屉、弹窗 |
| `duration.4` | `320ms` | 路由切换、视图过渡 |
| `easing.enter / exit / inout` | `cubic-bezier(.2,.8,.2,1)` / `cubic-bezier(.4,0,1,1)` / `ease-in-out` | 入场 / 出场 / 位移 |

---

## 二、七态清单

核查类产品的真实使用场景是「数据脏、接口抖、用户点错」，只做默认态等于只做了演示。
每个可交互元素按下表逐态落实，样式写在 `design-system/theme.qss`：

| 状态 | QSS 表达 | 落在哪些控件 |
|------|----------|--------------|
| 默认 | 基础规则（表面底 + hairline 边框 + 6px 圆角） | 全部控件 |
| 悬停 | `:hover`（行 `row-hover` 底 / 控件边框转主色） | 按钮、图标按钮、输入框、表格行、菜单项、页签 |
| 按下 | `:pressed`（底色转 `surface-muted`；主按钮转 `primary-pressed`） | 按钮、图标按钮 |
| 焦点可见 | `:focus`（2px `color.ring` 描边） | 按钮、图标按钮、输入框、下拉、表格、页签、复选框 |
| 禁用 | `:disabled`（底 `surface-muted`、字 `foreground-placeholder`） | 按钮、输入框、下拉、表格单元格、菜单项 |
| 加载 | `QProgressBar` 进度条 + `QLabel[state="loading"]` 阶段文案 + `QWidget[role="skeleton"]` 骨架块 | 跑批时的表格区、摘要条 |
| 加载（进度条配色） | chunk 用浅底 `row-selected` + 1px 主色描边，不用深色实心 | 文字压在 chunk 上仍可读；阶段长文案另走 `state="loading"` 标签 |
| 空 / 错 | `QLabel[state="empty"]`（灰字 + 下一步提示）/ `QLabel[state="error"]`（红字 + 红底 + 红边，写清哪一步失败、影响了哪几条） | 差异清单表空态、只读视图不可用时 |

状态标签另有一套属性选择器，颜色不单独承载含义（WCAG 1.4.1）：

| 业务状态 | 选择器 | 颜色 |
|----------|--------|------|
| 可判定-差异 | `QLabel[status="diff"]` | `danger` |
| 可判定-一致 | `QLabel[status="same"]` | `success` |
| 待核实 | `QLabel[status="unverified"]` | `warning` |
| 应排除 | `QLabel[status="excluded"]` | `foreground-muted` |
| 批次提示 | `QLabel[status="info"]` | `info` |

---

## 三、焦点可见描边做法

- **规则**：`uis/UI_BASELINE.md` 要求焦点环可见（WCAG 2.4.7），且不允许 `outline: none` 了事。
- **Web 端写法**：`outline: 2px solid var(--color-ring); outline-offset: 2px;`
- **Qt 端写法**：Qt 的 QSS **没有** `:focus-visible` 伪状态，只有 `:focus`。
  本项目用等价做法：`:focus` 时把 1px 边框换成 **2px `color.ring` 描边**
  （见 `theme.qss` 中 `QPushButton:focus` / `QLineEdit:focus` / `QComboBox:focus` /
  `QTableView:focus` / `QTabBar::tab:focus` 等规则）。边框加粗不改变控件尺寸，不引起布局跳动。
- **键盘可达**：焦点环颜色 `color.ring`（`#1E40AF`）与相邻白底对比度 ≥ 3:1，符合 WCAG 1.4.11。
- **机检**：`theme.qss` 中 `:focus` 规则数 ≥ 10，测试 `tests/test_theme_tokens.py` 断言其存在。

---

## 四、动效三处落点

动效只落三处，多了就是装饰（`uis/UI_BASELINE.md` 第六节）：

| 落点 | 时长令牌 | 时长 | 表现 | 实现位置 |
|------|----------|------|------|----------|
| 表格行悬停 | `duration.1` | 120ms | 行底色淡入 `color.row-hover` | 主窗口表格（任务 42） |
| 依据三栏展开 | `duration.3` | 240ms | 右侧三栏从右侧滑入并淡入 | 依据三栏（任务 43） |
| 新批次刷新 | `duration.2` | 180ms | 表格整体淡入一次 | 托盘批次到达处理（任务 15） |

缓动：入场 `easing.enter`（`cubic-bezier(.2,.8,.2,1)`），出场 `easing.exit`；
位移幅度不超过 24px，且必须同时带透明度变化，不单独动 `width/height/top/left`。

### 一次性降级开关

- **为什么需要**：部分院内机器（老旧显卡、远程桌面）打开动画会卡顿或残影；
  也有用户对动效敏感。院内工具必须给一个「一次关掉」的出口，不能让用户去改配置文件。
- **怎么用**：`settlement_impact.ui.theme.set_motion_scale(0)` 一次性把全部动效时长归零；
  随后 `theme.motion_scale()` 读回当前比例（`0.0` 表示已关闭）。
  该开关只影响时长，不影响任何业务状态与判定结果。
- **实现约定**：动效时长统一从 `theme.motion_duration("hover" | "expand" | "refresh" | "route")`
  取，取值已乘上当前比例；代码里**不得**直接写毫秒数。
- **Web 端等价物**：Qt QSS 不支持 `@media (prefers-reduced-motion: reduce)`，
  本项目的等价实现就是上面这个开关，`theme.qss` 头部已注明该对应关系。

---

## 五、编译流程

| 步骤 | 命令 | 产物 |
|------|------|------|
| 改令牌 | 编辑 `design-system/tokens.json` | 令牌真源 |
| 编译 QSS | `PYTHONPATH=src python3 -c "from settlement_impact.ui import theme; theme.write_qss()"` | `design-system/theme.qss` |
| 编译 CSS | `PYTHONPATH=src python3 -c "from settlement_impact.ui import theme; theme.write_tokens_css()"` | `design-system/tokens.css` |
| 运行时装载 | `settlement_impact.ui.theme.apply_theme(app)` | 应用字体 + 样式表 |
| 机检 | `python3 ../cf_ui_ref.py --audit .` | 体检报告 |

令牌引用写法：`{"$value": "{duration.1}", "$type": "duration"}` 会被编译期解析成实际值，
令牌之间不重复写字面量。

---

## 六、与基线的取舍说明

| 项 | 本项目取值 | 与 `uis/UI_BASELINE.md` 的关系 |
|----|------------|-------------------------------|
| 页面背景 | `#F8FAFC` | 基线给的是 `#F7F8F8` 一类的柔和底；本轮立项（task.json）锁定 `#F8FAFC`，两者同为冷白，视觉差异可忽略 |
| 语义四色 | `#15803D / #B45309 / #B91C1C / #0E7490` | 比基线取值略深一档，在白底上的对比度更高（均 ≥ 4.5:1） |
| QSS 字号单位 | px（逻辑像素） | 基线的「字号用 rem」是 Web 端规则；Qt QSS 没有 rem 单位，px 在各平台都等于同一逻辑尺寸，改用 pt 反而会在 Windows 上放大 1.33 倍。机检的 `PX_FONT_SIZE` 提示属 Web 规则误用于桌面端 |
| QSS 阴影 | 用 hairline 边框表达分层 | QSS 不支持 `box-shadow`；`shadow.1/2/3` 保留给导出的 HTML 材料使用 |
| 焦点态 | `:focus` 2px 描边 | Qt 无 `:focus-visible`，见第三节 |
| 降级开关 | `set_motion_scale(0)` | 替代 Web 端 `prefers-reduced-motion` 媒体查询 |

---

## 七、样张实测（令牌层）

令牌与 `theme.qss` 不是文档，是**真跑起来**的一层：`scripts/render_theme_specimen.py`
在 `QT_QPA_PLATFORM=offscreen` 下用真实 Qt 控件渲染令牌层并抓图，QSS 语法错误、
令牌缺项、焦点环丢失都会在这里直接暴露。

```bash
QT_QPA_PLATFORM=offscreen python3 scripts/render_theme_specimen.py
```

| 产物 | 内容 |
|------|------|
| `docs/screenshots/theme-specimen-01-controls.png` | 控件全景：标题、摘要条、差异清单表（数值列右对齐 + 等宽数字）、主/次/幽灵/危险/禁用按钮、输入框与错误态、下拉、勾选、页签、进度条 |
| `docs/screenshots/theme-specimen-02-states.png` | 状态标签五色（每色都带文字，不靠颜色单独承载含义）+ 加载 / 空 / 错三态 |

**边界说明**：这两张是**主题样张**，用于校验令牌层；产品主屏（差异清单 + 依据三栏 +
发言抽屉）的实测截图在主界面任务采集，届时另存 `docs/screenshots/`，两者不混用，
也不用样张冒充主屏。

---

## 八、主屏骨架与图标资源

### 8.1 一屏一个主角的骨架布局

`src/settlement_impact/ui/skeleton.py` 用令牌搭出主屏灰度骨架，**不接任何业务逻辑**：

| 区域 | 类 | 主角权重 |
|------|----|----------|
| 顶部摘要条（合计差额 / 已确认 / 待核实 / 已排除） | `SummaryBar` | 配角 |
| 差异清单表位（列头 + 筛选行 + 占位表模型） | `DifferenceListPanel` | **主角，默认占六成宽** |
| 依据三栏位（结算清单原始行 / 院内成本表对应行 / 制度条款原文） | `EvidencePanel` | 配角，占四成宽 |
| 可折叠发言抽屉位（默认收起） | `SpeechDrawer` | 配角 |
| 动作条（两个幽灵按钮 + **唯一**主按钮「确认并回写待办」） | `ActionBar` | 配角 |

分隔条左右比例由 `_RatioSplitter` 维持（清单 60% / 三栏 40%）；用户手动拖过之后不再自动重排。
主按钮全屏只有一个，已确认条目为 0 时呈禁用态并给出禁用原因。

### 8.2 七态在骨架层的落法

| 状态 | 落法 | 位置 |
|------|------|------|
| 悬停 / 按下 / 焦点可见 / 禁用 | QSS 伪状态（`:hover` / `:pressed` / `:focus` / `:disabled`） | `theme.qss` 各控件规则 |
| 加载 / 空 / 错 | `StateHost` 状态位容器 + 覆盖层文案 | `theme.qss` 的 `role="state-host"` 规则 |

`state-class` 动态属性是**程序侧可读的状态镜像**（`state-default` … `state-error` 八类名）：
真实交互仍走伪状态，镜像的价值在于让离屏截图与自动机检能核对「七态是否齐全、
是否真被设置过」。边框宽度恒为 1px，切换状态不改几何，不引起布局跳动。

### 8.3 图标管线

图标是 Lucide SVG（ISC 许可），随仓库入库，不联网也能跑：

```
scripts/fetch_icons.py  →  icons/*.svg  →  ui/icons.py（按令牌取色 + 按令牌尺寸渲染）→  QIcon
```

- `ui/icons.py` 把 SVG 里的 `stroke="currentColor"` 换成令牌里的实际色值：
  Qt 的 SVG 渲染器不解析 CSS 关键字，不换就是黑图标。
- 尺寸走 `size.icon` / `size.icon-lg` 令牌，代码里不写死像素。
- 资源缺失时降级为空图标（界面回落到纯文字），不抛异常打断界面。
- 图标目录可用环境变量 `SETTLEMENT_ICONS_DIR` 指向院内自备品牌图标。

### 8.4 两个容易踩的 Qt 坑

| 坑 | 现象 | 处置 |
|----|------|------|
| 自定义 QWidget 子类不画样式表底色 | QSS 规则写了，界面却没变 | 显式 `setAttribute(Qt.WA_StyledBackground, True)`（见 `skeleton._styled`） |
| 给所有 `QWidget` 铺底色 | 白卡片里的标签铺成页面底色，变成一块块灰斑 | 底色只落在窗口与有 `role` 的容器上，`QLabel` 显式透明 |

### 8.5 骨架样张

```bash
QT_QPA_PLATFORM=offscreen python3 scripts/render_skeleton_specimen.py
```

| 产物 | 内容 |
|------|------|
| `docs/screenshots/skeleton-01-main.png` | 主屏骨架默认态（1440×900）：摘要条 + 清单表位 + 依据三栏位 + 抽屉位 + 唯一主按钮 |
| `docs/screenshots/skeleton-02-states.png` | 加载 / 空 / 错三态（清单区加载中、三栏空态、抽屉错态） |

这两张是**骨架样张**，用于校验容器与状态位；产品主屏（带真实差异行与依据内容）的实测截图
在收尾任务采集，届时另存 `docs/screenshots/`，两者不混用。

---

## 九、待人工确认

- [ ] 主色是否改用贵院识别色（当前 `#1E40AF` 为通用深蓝，饱和度已压在 60% 以下）
- [ ] 强调色 `#D97706` 是否与院内既有系统的主色冲突
- [ ] 院内机器实际安装的中文字体族（`font.family.fallbacks` 命中情况）
- [ ] 深浅色：当前只交付浅色一套令牌；如需深色，须另起 `color.*-dark` 一组令牌，不靠反相
