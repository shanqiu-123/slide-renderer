# -*- coding: utf-8 -*-
"""slide-renderer：JSON → 单页飞书 Slides XML（全屏叙事暗色版 v1 spec）

设计语言代码化：色板、字号阶梯、对齐轴、组件坐标全部是本文件顶部的 SPEC 常量，
渲染是纯函数——同一份 JSON 无论渲染多少次，输出 XML 字节级一致（无时间戳、无随机）。

JSON 契约：
{
  "kicker":  "第二章 · 方法",          # 页面标签（可空）
  "title":   "方法比结果更可复用",      # 陈述句主标（必填）
  "points":  ["第一点", "第二点"],      # 正文要点，0~3 条
  "kpi":     {"value": "3 套", "label": "成稿产出"},   # 可空；大数字 + 小标签
  "section": 2, "total_sections": 4,   # 进度点：当前章 / 总章数（可空）
  "note":    "先看整体路线……"           # 演讲备注（可空）
}

用法：
  python slide_render.py page.json page.xml     # 渲染单页
  python slide_render.py --selftest             # 确定性自检：同一 JSON 渲染 5 次哈希一致
"""
import hashlib
import json
import sys
from pathlib import Path

# ── 设计语言 spec（全屏叙事暗色版 v1）────────────────────────────────
SPEC = {
    "canvas": {"width": 960, "height": 540},
    "palette": {
        "bg": "rgb(24, 24, 24)",
        "text_primary": "rgba(245, 241, 233, 1)",
        "text_secondary": "rgba(156, 156, 148, 1)",
        "accent": "rgba(212, 165, 90, 1)",
        "dot_dim": "rgba(70, 70, 66, 1)",
    },
    # 字号阶梯：全稿只允许这 4 档（与 ppt-doctor narrative 规格一致）
    "font_tiers": {"hero": 68, "title": 40, "body": 21, "caption": 14},
    # 对齐轴：主轴 x=80（与敦煌稿实测主轴一致）
    "axis": {"left": 80, "right": 880},
    # 组件坐标（页面级常量，逐页一致）
    "component": {
        "kicker":  {"x": 80, "y": 64, "w": 500, "h": 24},
        "title":   {"x": 80, "y": 104, "w": 800, "h": 110},
        "points":  {"x": 80, "y": 240, "w": 540, "h": 220},
        "kpi_num": {"x": 680, "y": 240, "w": 200, "h": 90},
        "kpi_label": {"x": 680, "y": 336, "w": 200, "h": 24},
        "dots":    {"x": 800, "y": 66, "size": 8, "gap": 16},
    },
}

FOOTER_LIMIT_Y = 476  # 页脚线：所有元素 bottom 不得超过


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _shape_text(text, *, x, y, w, h, text_type, font, color,
                bold=None, letter_spacing=None, line_spacing=None, wrap=None,
                align=None, ref=None):
    attrs = f'type="text" topLeftX="{x}" topLeftY="{y}" width="{w}" height="{h}"'
    if ref:
        attrs += f' refId="{ref}"'
    c_attrs = f'textType="{text_type}" fontSize="{font}" color="{color}"'
    if bold:
        c_attrs += ' bold="true"'
    if letter_spacing:
        c_attrs += f' letterSpacing="{letter_spacing}"'
    if line_spacing:
        c_attrs += f' lineSpacing="{line_spacing}"'
    if align:
        c_attrs += f' textAlign="{align}"'
    if wrap is False:
        c_attrs += ' wrap="false"'
    return (f"<shape {attrs}><content {c_attrs}><p>{esc(text)}</p></content></shape>")


def render_slide(page: dict) -> str:
    """渲染单页 JSON → <slide> XML 字符串。元素顺序固定，保证字节级确定。"""
    S = SPEC
    P = S["palette"]
    F = S["font_tiers"]
    C = S["component"]
    title = page["title"]
    parts = []

    # 1. 背景
    parts.append(
        '<style><fill><fillColor color="rgb(24, 24, 24)"/></fill></style>'
    )
    parts.append("<data>")

    # 2. 进度点（右上角，当前章实心 accent，其余浅灰）
    if page.get("total_sections"):
        total = int(page["total_sections"])
        current = int(page.get("section") or 1)
        dx, dy, size, gap = C["dots"]["x"], C["dots"]["y"], C["dots"]["size"], C["dots"]["gap"]
        for i in range(1, total + 1):
            color = P["accent"] if i == current else P["dot_dim"]
            parts.append(
                f'<shape type="ellipse" topLeftX="{dx + (i - 1) * (size + gap)}" '
                f'topLeftY="{dy}" width="{size}" height="{size}">'
                f"<fill><fillColor color=\"{color}\"/></fill></shape>"
            )

    # 3. 页面标签
    if page.get("kicker"):
        c = C["kicker"]
        parts.append(
            f'<shape type="text" topLeftX="{c["x"]}" topLeftY="{c["y"]}" '
            f'width="{c["w"]}" height="{c["h"]}">'
            f'<content textType="caption" fontSize="{F["caption"]}" color="{P["accent"]}" '
            f'letterSpacing="2" wrap="false"><p>{esc(page["kicker"])}</p></content></shape>'
        )

    # 4. 主标（陈述句）
    c = C["title"]
    parts.append(
        f'<shape type="text" topLeftX="{c["x"]}" topLeftY="{c["y"]}" '
        f'width="{c["w"]}" height="{c["h"]}">'
        f'<content textType="title" fontSize="{F["title"]}" color="{P["text_primary"]}" '
        f'bold="true" wrap="false"><p>{esc(title)}</p></content></shape>'
    )

    # 5. 正文要点（≤3 条，等轴左对齐）
    points = page.get("points") or []
    if points:
        ps = "".join(f"<p>{esc(p)}</p>" for p in points[:3])
        c = C["points"]
        parts.append(
            f'<shape type="text" topLeftX="{c["x"]}" topLeftY="{c["y"]}" '
            f'width="{c["w"]}" height="{c["h"]}">'
            f'<content textType="body" fontSize="{F["body"]}" color="{P["text_secondary"]}" '
            f'lineSpacing="multiple:2">{ps}</content></shape>'
        )

    # 6. KPI：大数字 + 小标签（同轴右块，等宽对齐）
    kpi = page.get("kpi")
    if kpi:
        parts.append(_shape_text(
            kpi["value"], x=C["kpi_num"]["x"], y=C["kpi_num"]["y"],
            w=C["kpi_num"]["w"], h=C["kpi_num"]["h"],
            text_type="headline", font=F["hero"], color=P["accent"],
            bold=True, wrap=False,
        ))
        parts.append(_shape_text(
            kpi["label"], x=C["kpi_label"]["x"], y=C["kpi_label"]["y"],
            w=C["kpi_label"]["w"], h=C["kpi_label"]["h"],
            text_type="caption", font=F["caption"], color=P["text_secondary"],
            wrap=False,
        ))

    parts.append("</data>")

    # 7. 演讲备注
    if page.get("note"):
        parts.append(
            '<note><content textType="body">'
            f"<p>{esc(page['note'])}</p></content></note>"
        )

    return "<slide>" + "".join(parts) + "</slide>"


def render_file(json_path: str, xml_path: str) -> str:
    page = json.loads(Path(json_path).read_text(encoding="utf-8"))
    xml = render_slide(page)
    Path(xml_path).write_text(xml, encoding="utf-8")
    return xml


def selftest() -> None:
    """确定性验收：同一 JSON 渲染 5 次，SHA256 字节级一致。"""
    page = {
        "kicker": "第二章 · 方法",
        "title": "方法比结果更可复用",
        "points": ["规范先落档，再动手写页", "同一份 JSON 渲染多次结果一致", "spec 外的取值直接报错"],
        "kpi": {"value": "3 套", "label": "成稿产出"},
        "section": 2, "total_sections": 4,
        "note": "先看整体路线：设计语言已代码化，渲染不再依赖会话记忆。",
    }
    hashes = set()
    for _ in range(5):
        hashes.add(hashlib.sha256(render_slide(page).encode("utf-8")).hexdigest())
    assert len(hashes) == 1, f"渲染不确定：{len(hashes)} 种不同输出"
    print(f"SELFTEST OK  sha256={hashes.pop()[:16]}…")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        selftest()
    elif len(sys.argv) == 3:
        render_file(sys.argv[1], sys.argv[2])
        print(f"OK -> {sys.argv[2]}")
    else:
        print(__doc__)
        sys.exit(2)
