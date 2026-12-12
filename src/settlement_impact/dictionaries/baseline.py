"""分组基准表：病组码 → MDC / ADRG 类 / ADRG 类型 + grouping_version。

口径来源：医保办发〔2019〕36 号《CHS-DRG 分组方案》（26 MDC → 376 ADRG → DRG，CV<1）。
ADRG 逐条明细未收录时只到「ADRG 类 / 类型」粒度，并显式标注粒度上限，不伪造细分组。
版本比对：本期 grouping_version 与基准不一致时只报「基准待更新」，不出差异结论。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_GROUPING_VERSION = "CHS-DRG-1.1-2019版36号"


class BaselineOutdatedError(RuntimeError):
    """本期分组版本与基准不一致，只提示基准待更新，不产生差异结论。"""

    def __init__(self, current: str, baseline: str):
        self.current = current
        self.baseline = baseline
        super().__init__(f"基准待更新：本期 grouping_version={current}，基准={baseline}")


@dataclass(frozen=True)
class BaselineEntry:
    drg_code: str
    mdc: str
    adrg_class: str
    adrg_type: str  # 外科 / 非手术室操作 / 内科
    grouping_version: str
    effective_from: str
    source_doc: str
    granular_upper_bound: str = "ADRG 类/类型"  # 粒度上限，明细未收录时显式标注


@dataclass(frozen=True)
class BaselineTable:
    grouping_version: str
    source: str  # official | cache | domain_fallback
    entries: tuple[BaselineEntry, ...]
    mdc_count: int = 0
    adrg_count: int = 0
    drg_count: int = 0

    def meta(self) -> dict:
        return {
            "grouping_version": self.grouping_version,
            "source": self.source,
            "mdc_count": self.mdc_count,
            "adrg_count": self.adrg_count,
            "drg_count": self.drg_count,
        }


# 26 个 MDC 全表（医保办发〔2019〕36 号），编码 → 名称
MDC_TABLE: dict[str, str] = {
    "MDCA": "先期分组疾病及相关操作", "MDCB": "神经系统疾病及功能障碍",
    "MDCC": "眼疾病及功能障碍", "MDCD": "头颈、耳、鼻、口、咽疾病及功能障碍",
    "MDCE": "呼吸系统疾病及功能障碍", "MDCF": "循环系统疾病及功能障碍",
    "MDCG": "消化系统疾病及功能障碍", "MDCH": "肝、胆、胰疾病及功能障碍",
    "MDCI": "肌肉、骨骼疾病及功能障碍", "MDCJ": "皮肤、皮下组织及乳腺疾病及功能障碍",
    "MDCK": "内分泌、营养、代谢疾病及功能障碍", "MDCL": "肾脏及泌尿系统疾病及功能障碍",
    "MDCM": "男性生殖系统疾病及功能障碍", "MDCN": "女性生殖系统疾病及功能障碍",
    "MDCO": "妊娠、分娩及产褥期", "MDCP": "新生儿及其他围产期新生儿疾病",
    "MDCQ": "血液、造血器官及免疫疾病和功能障碍", "MDCR": "骨髓增生疾病和功能障碍，低分化肿瘤",
    "MDCS": "感染及寄生虫病（全身性或不明确部位的）", "MDCT": "精神疾病及功能障碍",
    "MDCU": "酒精/药物使用及其引起的器质性精神功能障碍", "MDCV": "创伤、中毒及药物毒性反应",
    "MDCW": "烧伤", "MDCX": "影响健康因素及其他就医情况",
    "MDCY": "HIV感染疾病及相关操作", "MDCZ": "多发严重创伤",
}
ADRG_TOTAL = 376  # 167 外科 + 22 非手术操作 + 187 内科


def _adrg_type(second: str) -> str:
    """DRG 第 2 位：A-J 外科；K-Q 非手术室操作；R-Z 内科。"""
    if "A" <= second <= "J":
        return "外科"
    if "K" <= second <= "Q":
        return "非手术室操作"
    if "R" <= second <= "Z":
        return "内科"
    return "未知"


def _mdc_of(first: str) -> str:
    key = f"MDC{first}"
    return key if key in MDC_TABLE else ""


def build_domain_fallback_table() -> BaselineTable:
    """断网且无缓存时，回退到 domain/groupers 的 CHS-DRG 口径建表（不产出空表）。"""
    entries: list[BaselineEntry] = []
    # 以 MDC 首字母为骨架建 ADRG 类条目；ADRG 明细未收录，只到类/类型粒度。
    for letter in MDC_TABLE:
        code = letter[3]
        for second, typ in (("B", "外科"), ("R", "内科")):
            entries.append(BaselineEntry(
                drg_code=f"{code}{second}",
                mdc=letter,
                adrg_class=f"{code}{second}（ADRG 类）",
                adrg_type=typ,
                grouping_version=DEFAULT_GROUPING_VERSION,
                effective_from="2019-10",
                source_doc="医保办发〔2019〕36号 / domain/groupers/CHS-DRG分组逻辑.md",
            ))
    return BaselineTable(
        grouping_version=DEFAULT_GROUPING_VERSION,
        source="domain_fallback",
        entries=tuple(entries),
        mdc_count=len(MDC_TABLE),
        adrg_count=ADRG_TOTAL,
        drg_count=len(entries),
    )


def load_table(path: str | Path) -> BaselineTable:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return BaselineTable(
        grouping_version=raw["grouping_version"],
        source=raw.get("source", "cache"),
        entries=tuple(BaselineEntry(**e) for e in raw["entries"]),
        mdc_count=raw.get("mdc_count", 0),
        adrg_count=raw.get("adrg_count", 0),
        drg_count=raw.get("drg_count", 0),
    )


def save_table(table: BaselineTable, path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "grouping_version": table.grouping_version,
        "source": table.source,
        "mdc_count": table.mdc_count,
        "adrg_count": table.adrg_count,
        "drg_count": table.drg_count,
        "entries": [asdict(e) for e in table.entries],
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def check_version(current: str, table: BaselineTable) -> None:
    """版本不一致时抛「基准待更新」，调用方据此只出提示、不出差异结论。"""
    if current != table.grouping_version:
        raise BaselineOutdatedError(current, table.grouping_version)


def match_path(drg_code: str, table: BaselineTable, current_version: str | None = None) -> BaselineEntry | None:
    """按病组码匹配分组路径；版本不一致时抛 BaselineOutdatedError。"""
    if current_version is not None:
        check_version(current_version, table)
    code = (drg_code or "").strip().upper()
    if not code:
        return None
    # 精确匹配
    for entry in table.entries:
        if entry.drg_code.upper() == code:
            return entry
    # 前缀匹配（前两位 = ADRG 类）
    if len(code) >= 2:
        for entry in table.entries:
            if entry.drg_code.upper() == code[:2]:
                return entry
    return None


def granularity_note(entry: BaselineEntry | None) -> str:
    if entry is None:
        return "病组路径无法匹配，标待核实（不硬判）"
    return f"粒度上限：{entry.granular_upper_bound}（ADRG 逐条明细未收录，不伪造细分组）"
