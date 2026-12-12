"""章节队列：经营分析会材料模板 → 章节 slug / order / depth（ReDoS 安全）。

源证据 github_ref/BettaFish/ReportEngine/core/template_parser.py::parse_template_sections
产出 slug / order / depth / 章节号，_classify_line 判定行类型，_build_slug 生成稳定 slug，
正则刻意避开 .* 以防正则 DoS。医院侧：把经营分析会材料模板解析成章节队列。
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# 关键点：只用有界量词 [^#]{0,120}，绝不用 .* / .+ 造成回溯爆炸
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+([^#\n]{1,120})$")
_SECTION_NO_RE = re.compile(r"^(\d+(?:\.\d+){0,3})[ \t、.]+")


class TemplateSecurityError(ValueError):
    """模板含危险样式（如超长行 / 嵌套量词），拒绝解析。"""


@dataclass(frozen=True)
class Section:
    order: int
    depth: int
    title: str
    slug: str
    section_no: str
    line_no: int


def _build_slug(title: str) -> str:
    """中文安全 slug：同标题稳定、跨模板不冲突、非法字符回落为 hash 后缀。"""
    normalized = unicodedata.normalize("NFKC", title).strip()
    parts: list[str] = []
    for ch in normalized:
        if ch.isalnum() or ch == "-":
            parts.append(ch.lower())
        else:
            parts.append("-")
    slug = re.sub(r"-{2,}", "-", "".join(parts)).strip("-")
    if not slug:
        # 全非法字符：用稳定十六进制 hash 回落，不用随机值
        import hashlib
        slug = "sec-" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]
    return slug


def parse_template_sections(template: str) -> list[Section]:
    """解析 Markdown-ish 模板为章节队列。恶意超长行直接拒，避免正则回溯。"""
    lines = template.splitlines()
    sections: list[Section] = []
    for idx, line in enumerate(lines):
        if len(line) > 2000:
            raise TemplateSecurityError(f"第 {idx+1} 行超过 2000 字符，拒绝解析（防 ReDoS）")
        match = _HEADING_RE.match(line)
        if not match:
            continue
        hashes, title = match.group(1), match.group(2).strip()
        no_match = _SECTION_NO_RE.match(title)
        section_no = no_match.group(1) if no_match else ""
        sections.append(Section(
            order=len(sections) + 1,
            depth=len(hashes),
            title=title,
            slug=_build_slug(title),
            section_no=section_no,
            line_no=idx + 1,
        ))
    return sections


DEFAULT_TEMPLATE = """# 医保清算差异经营分析会材料

## 1 本期概况
### 1.1 差异总量与分布
## 2 重点科室差异
### 2.1 心血管内科
### 2.2 呼吸内科
## 3 依据与待核实项
## 4 结论与下一步
"""


def reference_diff(section: Section, diff_id: str) -> str:
    """章节引用差异 id，渲染时可点回差异与行号。"""
    return f"[{section.slug}#{diff_id}]"
