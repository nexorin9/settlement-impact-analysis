"""经营分析会材料 HTML 渲染 + CSV 清单导出。

样式取自 design-system/tokens.json 派生的 CSS 镜像（tokens.css），一屏一个主角、表格为主角；
已确认与待核实条目分列展示，差异章节引用差异 id 并可点回行号。
"""
from __future__ import annotations

import csv
import html
from pathlib import Path

from .ir import IRDocument, validate_or_raise

TOKENS_CSS_REL = "design-system/tokens.css"


def render_html(doc: IRDocument, tokens_css: str = "") -> str:
    """IR → HTML。缺锚点章节被 IR 校验拦下，不出半成品。"""
    validate_or_raise(doc)
    title = html.escape(doc.title)
    css = tokens_css or _fallback_css()
    parts = [
        "<!DOCTYPE html>",
        '<html lang="zh-CN"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{title}</title>",
        f"<style>{css}</style></head><body>",
        f'<main class="material"><h1>{title}</h1>',
    ]
    for sec in doc.sections:
        parts.append(f'<section class="chapter" data-slug="{html.escape(sec.slug)}">')
        parts.append(f'<h{sec.depth}>{html.escape(sec.title)}</h{sec.depth}>')
        parts.append(f'<span class="state state-{html.escape(sec.state_label)}">{html.escape(sec.state_label)}</span>')
        if sec.body:
            parts.append(f'<p>{html.escape(sec.body)}</p>')
        # 依据锚点表（表格为主角，可点回行号与条款号）
        parts.append('<table><thead><tr><th>依据</th><th>来源</th><th>定位</th></tr></thead><tbody>')
        for a in sec.anchors:
            parts.append(
                "<tr>"
                f"<td>{html.escape(a.label)}</td>"
                f"<td>{html.escape(a.source_ref)}</td>"
                f'<td><a href="#{html.escape(a.locator.replace(" ", "-"))}">{html.escape(a.locator)}</a></td>'
                "</tr>"
            )
        parts.append("</tbody></table>")
        if sec.diff_refs:
            refs = " ".join(f'<code class="diff-ref">{html.escape(r)}</code>' for r in sec.diff_refs)
            parts.append(f'<p class="diff-refs">{refs}</p>')
        parts.append("</section>")
    parts.append("</main></body></html>")
    return "\n".join(parts)


def _fallback_css() -> str:
    """tokens.css 读取不到时从 tokens.json 派生最小回退，代码里不写裸色值/裸字号。"""
    import json
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parents[2]  # 项目根
    tokens_path = root / "design-system" / "tokens.json"

    def tv(path: str, default: str) -> str:
        try:
            raw = json.loads(tokens_path.read_text(encoding="utf-8"))
            node: object = raw
            for part in path.split("."):
                node = node[part]  # type: ignore[index]
            if isinstance(node, dict):
                node = node.get("$value", default)
            return str(node)
        except (OSError, ValueError, KeyError, TypeError):
            return default

    bg = tv("color.background", "var(--surface, white)")
    fg = tv("color.foreground", "var(--text, inherit)")
    border = tv("color.border", "var(--border, gray)")
    return (
        "body{font-family:var(--font-sans);"
        f"margin:0;background:{bg};color:{fg};"
        "}"
        "main{max-width:1280px;margin:0 auto;padding:var(--space-6);"
        "}"
        "table{border-collapse:collapse;width:100%;"
        "}"
        f"th,td{{border-bottom:1px solid {border};padding:var(--space-2);text-align:left;font-size:var(--text-base);"
        "}"
        f"th{{background:{bg};"
        "}"
        ".state{display:inline-block;padding:var(--space-1) var(--space-2);"
        "border-radius:var(--radius-1);font-size:var(--text-xs);"
        "}"
        ".diff-ref{font-family:var(--font-mono);font-size:var(--text-xs);"
        "}"
    )


def load_tokens_css(project_root: str | Path) -> str:
    """从 design-system/tokens.json 派生的 tokens.css 读取样式。"""
    p = Path(project_root) / TOKENS_CSS_REL
    return p.read_text(encoding="utf-8") if p.exists() else ""


def export_csv(rows: list[list[str]], header: list[str], path: str | Path) -> Path:
    """导出 CSV 清单附件（UTF-8 BOM，Excel 直接打开）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return p


def render_to_file(doc: IRDocument, out_html: str | Path, project_root: str | Path | None = None) -> Path:
    tokens = load_tokens_css(project_root) if project_root else ""
    p = Path(out_html)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_html(doc, tokens), encoding="utf-8")
    return p
