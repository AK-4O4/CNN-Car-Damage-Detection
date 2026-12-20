"""Generate the 9-slide widescreen CCA presentation (.pptx) and matching 16:9 HTML preview.

Outputs:
  - docs/Fleet_Damage_Detection_Presentation.pptx
  - docs/slides_preview.html

Design theme:
  - Crisp White (#FFFFFF) and Soft Mint-Stone (#F4F7F6)
  - Deep Emerald Teal (#064E3B / #0F766E / #14B8A6) primary accents
  - Warm Coral / Vermilion (#EA580C / #DC2626) alert and KPI highlights
  - Rich Charcoal (#18181B / #3F3F46 / #52525B) typography
  - Zero navy/cobalt blues, zero em/en dashes, zero banned AI phrasing
"""

from __future__ import annotations

import html
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = Path(__file__).resolve().parent
ASSETS_DIR = DOCS_DIR / "assets"
PPTX_PATH = DOCS_DIR / "Fleet_Damage_Detection_Presentation.pptx"
HTML_PATH = DOCS_DIR / "slides_preview.html"

SLIDE_W_IN = 13.333333
SLIDE_H_IN = 7.5
SLIDE_W_EMU = 12192000
SLIDE_H_EMU = 6858000
PX_PER_IN = 96.0

FONT_SANS = "Segoe UI"
FONT_MONO = "Consolas"

# Strict Emerald Teal, Crisp White, Mint-Stone, Warm Coral, Charcoal palette
C_WHITE = "#FFFFFF"
C_MINT_BG = "#F4F7F6"
C_MINT_TINT = "#ECFDF5"
C_TEAL_LIGHT = "#CCFBF1"
C_TEAL_BRIGHT = "#14B8A6"
C_TEAL = "#0F766E"
C_FOREST = "#064E3B"
C_CORAL = "#EA580C"
C_CORAL_BG = "#FFF7ED"
C_RED = "#DC2626"
C_RED_BG = "#FEF2F2"
C_AMBER = "#D97706"
C_AMBER_BG = "#FFFBEB"
C_CHARCOAL = "#18181B"
C_TEXT_BODY = "#3F3F46"
C_TEXT_MUTED = "#52525B"
C_TEXT_SUBTLE = "#71717A"
C_BORDER = "#D5E0DD"
C_BORDER_STRONG = "#99C2BA"

FORBIDDEN_HEXES = [
    "0D1B2E",
    "112D4E",
    "3F72AF",
    "0F172A",
    "1E293B",
    "334155",
    "475569",
    "64748B",
    "152338",
    "27374D",
]

BANNED_WORDS_PATTERN = re.compile(
    r"\b("
    r"crucial|pivotal|delve|showcase|showcases|showcasing|underscore|underscores|underscoring|"
    r"landscape|tapestry|intricate|intricacies|meticulous|meticulously|bolstered|enhance|enhances|"
    r"enhanced|vibrant|additionally|leverage|leverages|leveraging|seamlessly|seamless|"
    r"comprehensive|actually|enduring|garner|highlight|highlights|highlighting|interplay|key|"
    r"quietly|robust|testament|valuable|profound|exemplifies|groundbreaking|renowned|"
    r"breathtaking|stunning|nestled|overall|ultimately"
    r")\b",
    re.IGNORECASE,
)

BANNED_PHRASES_PATTERN = re.compile(
    r"("
    r"not\s+just|not\s+only|not\s+merely|rather\s+than|at\s+its\s+core|"
    r"what\s+really\s+matters|the\s+real\s+question|let's\s+dive|here's\s+the\s+thing|"
    r"serves\s+as|stands\s+as|functions\s+as|operates\s+as|diverse\s+array|"
    r"align\s+with|aligns\s+with|deep\s+dive"
    r")",
    re.IGNORECASE,
)


def rgb(hex_str: str) -> RGBColor:
    h = hex_str.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


@dataclass
class AnimSpec:
    shape_id: int
    preset: str  # "fade", "fly", "wipe", "zoom"
    direction: str = "bottom"  # "left", "right", "top", "bottom", "center"
    delay_ms: int = 0
    dur_ms: int = 420
    node_type: str = "withEffect"  # "withEffect" or "afterEffect"


@dataclass
class HtmlElem:
    kind: str  # "rect", "text", "image", "table", "line"
    x: float
    y: float
    w: float
    h: float
    fill: str | None = None
    border: str | None = None
    border_w: float = 1.0
    radius: float = 0.0
    paragraphs: list[dict[str, Any]] = field(default_factory=list)
    valign: str = "top"
    pad: tuple[float, float, float, float] = (0.08, 0.12, 0.08, 0.12)
    img_rel: str | None = None
    table_data: dict[str, Any] | None = None
    anim: AnimSpec | None = None


@dataclass
class SlideRecord:
    index: int
    title: str
    transition_type: str
    elements: list[HtmlElem] = field(default_factory=list)
    anims: list[AnimSpec] = field(default_factory=list)
    notes: str = ""


class DeckBuilder:
    """Build synchronized .pptx slides (with native OOXML animations) and 16:9 HTML preview."""

    def __init__(self) -> None:
        self.prs = Presentation()
        self.prs.slide_width = Emu(SLIDE_W_EMU)
        self.prs.slide_height = Emu(SLIDE_H_EMU)
        self.blank_layout = self.prs.slide_layouts[6]
        self.records: list[SlideRecord] = []

    def new_slide(self, title: str, transition_type: str, notes: str) -> tuple[Any, SlideRecord]:
        slide = self.prs.slides.add_slide(self.blank_layout)
        # Set solid background white by default
        bg = slide.background
        bg.fill.solid()
        bg.fill.fore_color.rgb = rgb(C_WHITE)

        ns = slide.notes_slide
        ns.notes_text_frame.text = notes

        rec = SlideRecord(
            index=len(self.records) + 1,
            title=title,
            transition_type=transition_type,
            notes=notes,
        )
        self.records.append(rec)
        return slide, rec

    def _register_anim(
        self,
        rec: SlideRecord,
        shape_id: int,
        anim_cfg: tuple[str, str, int, str] | None,
    ) -> AnimSpec | None:
        if anim_cfg is None:
            return None
        preset, direction, delay_ms, node_type = anim_cfg
        spec = AnimSpec(
            shape_id=shape_id,
            preset=preset,
            direction=direction,
            delay_ms=delay_ms,
            node_type=node_type,
        )
        rec.anims.append(spec)
        return spec

    def add_box(
        self,
        slide: Any,
        rec: SlideRecord,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        fill: str | None = None,
        border: str | None = None,
        border_pt: float = 1.0,
        rounded: bool = False,
        radius_px: float = 10.0,
        paragraphs: list[dict[str, Any]] | None = None,
        valign: str = "top",
        pad: tuple[float, float, float, float] = (0.08, 0.12, 0.08, 0.12),
        anim: tuple[str, str, int, str] | None = None,
    ) -> Any:
        shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
        shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
        if rounded:
            # Keep corner rounding subtle and uniform across varied aspect ratios
            min_dim = max(min(w, h), 0.1)
            shp.adjustments[0] = min(0.18, (radius_px / PX_PER_IN) / min_dim)

        if fill:
            shp.fill.solid()
            shp.fill.fore_color.rgb = rgb(fill)
        else:
            shp.fill.background()

        if border:
            shp.line.color.rgb = rgb(border)
            shp.line.width = Pt(border_pt)
        else:
            shp.line.fill.background()

        tf = shp.text_frame
        tf.word_wrap = True
        tf.margin_top = Inches(pad[0])
        tf.margin_right = Inches(pad[1])
        tf.margin_bottom = Inches(pad[2])
        tf.margin_left = Inches(pad[3])
        tf.vertical_anchor = {
            "top": MSO_ANCHOR.TOP,
            "middle": MSO_ANCHOR.MIDDLE,
            "bottom": MSO_ANCHOR.BOTTOM,
        }[valign]

        p_list = paragraphs or []
        if p_list:
            for idx, p_cfg in enumerate(p_list):
                p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                p.alignment = {
                    "left": PP_ALIGN.LEFT,
                    "center": PP_ALIGN.CENTER,
                    "right": PP_ALIGN.RIGHT,
                }[p_cfg.get("align", "left")]
                p.space_before = Pt(p_cfg.get("space_before", 0))
                p.space_after = Pt(p_cfg.get("space_after", 3))
                if "line_spacing" in p_cfg:
                    p.line_spacing = p_cfg["line_spacing"]

                runs = p_cfg.get("runs")
                if runs is None:
                    runs = [
                        {
                            "text": p_cfg.get("text", ""),
                            "size": p_cfg.get("size", 11),
                            "bold": p_cfg.get("bold", False),
                            "italic": p_cfg.get("italic", False),
                            "color": p_cfg.get("color", C_CHARCOAL),
                            "font": p_cfg.get("font", FONT_SANS),
                            "link": p_cfg.get("link"),
                            "underline": p_cfg.get("underline", False),
                        }
                    ]
                for r_idx, r_cfg in enumerate(runs):
                    run = p.add_run() if r_idx > 0 or len(p.runs) > 0 else p.add_run()
                    run.text = r_cfg["text"]
                    run.font.name = r_cfg.get("font", FONT_SANS)
                    run.font.size = Pt(r_cfg.get("size", 11))
                    run.font.bold = r_cfg.get("bold", False)
                    run.font.italic = r_cfg.get("italic", False)
                    run.font.color.rgb = rgb(r_cfg.get("color", C_CHARCOAL))
                    if r_cfg.get("underline") or r_cfg.get("link"):
                        run.font.underline = True
                    if r_cfg.get("link"):
                        run.hyperlink.address = r_cfg["link"]
        else:
            tf.paragraphs[0].text = ""

        spec = self._register_anim(rec, shp.shape_id, anim)
        rec.elements.append(
            HtmlElem(
                kind="rect",
                x=x,
                y=y,
                w=w,
                h=h,
                fill=fill,
                border=border,
                border_w=max(1.0, border_pt * 1.333),
                radius=radius_px if rounded else 0.0,
                paragraphs=p_list,
                valign=valign,
                pad=pad,
                anim=spec,
            )
        )
        return shp

    def add_image_fit(
        self,
        slide: Any,
        rec: SlideRecord,
        img_path: Path,
        box_x: float,
        box_y: float,
        box_w: float,
        box_h: float,
        *,
        anim: tuple[str, str, int, str] | None = None,
    ) -> Any:
        if not img_path.exists():
            raise FileNotFoundError(f"Missing slide image asset: {img_path}")
        with Image.open(img_path) as im:
            px_w, px_h = im.size
        img_aspect = px_w / px_h
        box_aspect = box_w / box_h
        if img_aspect >= box_aspect:
            draw_w = box_w
            draw_h = box_w / img_aspect
        else:
            draw_h = box_h
            draw_w = box_h * img_aspect
        draw_x = box_x + (box_w - draw_w) / 2.0
        draw_y = box_y + (box_h - draw_h) / 2.0

        pic = slide.shapes.add_picture(str(img_path), Inches(draw_x), Inches(draw_y), Inches(draw_w), Inches(draw_h))
        spec = self._register_anim(rec, pic.shape_id, anim)
        rec.elements.append(
            HtmlElem(
                kind="image",
                x=draw_x,
                y=draw_y,
                w=draw_w,
                h=draw_h,
                img_rel=f"assets/{img_path.name}",
                anim=spec,
            )
        )
        return pic

    def add_table(
        self,
        slide: Any,
        rec: SlideRecord,
        x: float,
        y: float,
        w: float,
        h: float,
        col_widths: list[float],
        headers: list[str],
        rows: list[list[str]],
        *,
        font_size: float = 9.5,
        header_bg: str = C_FOREST,
        stripe_bg: str = C_MINT_BG,
        anim: tuple[str, str, int, str] | None = None,
    ) -> Any:
        n_rows = 1 + len(rows)
        n_cols = len(headers)
        graphic_frame = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(h))
        tbl = graphic_frame.table
        for c_idx, cw in enumerate(col_widths):
            tbl.columns[c_idx].width = Inches(cw)

        def _style_cell(cell: Any, text: str, bg_hex: str, fg_hex: str, is_bold: bool, align_left: bool) -> None:
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(bg_hex)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if align_left else PP_ALIGN.CENTER
            run = p.add_run()
            run.text = text
            run.font.name = FONT_SANS
            run.font.size = Pt(font_size)
            run.font.bold = is_bold
            run.font.color.rgb = rgb(fg_hex)

        for c_idx, h_text in enumerate(headers):
            _style_cell(tbl.cell(0, c_idx), h_text, header_bg, C_WHITE, True, c_idx == 0)
        for r_idx, row in enumerate(rows):
            bg_hex = C_WHITE if r_idx % 2 == 0 else stripe_bg
            for c_idx, val in enumerate(row):
                _style_cell(tbl.cell(r_idx + 1, c_idx), val, bg_hex, C_CHARCOAL, c_idx == 0, c_idx == 0)

        spec = self._register_anim(rec, graphic_frame.shape_id, anim)
        rec.elements.append(
            HtmlElem(
                kind="table",
                x=x,
                y=y,
                w=w,
                h=h,
                table_data={
                    "col_widths": col_widths,
                    "headers": headers,
                    "rows": rows,
                    "font_size": font_size,
                    "header_bg": header_bg,
                    "stripe_bg": stripe_bg,
                },
                anim=spec,
            )
        )
        return graphic_frame

    def add_header_footer(
        self,
        slide: Any,
        rec: SlideRecord,
        slide_num: int,
        kicker: str,
        title: str,
    ) -> None:
        # Top split accent bar
        self.add_box(slide, rec, 0.0, 0.0, 11.333333, 0.07, fill=C_TEAL, pad=(0.0, 0.0, 0.0, 0.0))
        self.add_box(slide, rec, 11.333333, 0.0, 2.0, 0.07, fill=C_CORAL, pad=(0.0, 0.0, 0.0, 0.0))

        # Kicker pill
        self.add_box(
            slide,
            rec,
            0.55,
            0.22,
            4.55,
            0.27,
            fill=C_TEAL_LIGHT,
            rounded=True,
            radius_px=6.0,
            pad=(0.02, 0.10, 0.02, 0.10),
            valign="middle",
            paragraphs=[{"text": kicker, "size": 9.0, "bold": True, "color": C_FOREST, "space_after": 0}],
            anim=("fade", "center", 0, "withEffect"),
        )
        # Slide badge
        self.add_box(
            slide,
            rec,
            12.08,
            0.22,
            0.70,
            0.27,
            fill=C_MINT_BG,
            border=C_BORDER,
            rounded=True,
            radius_px=6.0,
            pad=(0.02, 0.04, 0.02, 0.04),
            valign="middle",
            paragraphs=[
                {
                    "text": f"0{slide_num} / 09",
                    "size": 9.0,
                    "bold": True,
                    "color": C_TEXT_MUTED,
                    "align": "center",
                    "space_after": 0,
                }
            ],
        )
        # Title
        self.add_box(
            slide,
            rec,
            0.55,
            0.53,
            12.23,
            0.46,
            pad=(0.0, 0.0, 0.0, 0.0),
            valign="middle",
            paragraphs=[{"text": title, "size": 21.0, "bold": True, "color": C_CHARCOAL, "space_after": 0}],
            anim=("fly", "left", 60, "withEffect"),
        )
        # Footer divider + caption
        self.add_box(slide, rec, 0.55, 7.06, 12.23, 0.015, fill=C_BORDER, pad=(0.0, 0.0, 0.0, 0.0))
        self.add_box(
            slide,
            rec,
            0.55,
            7.10,
            8.0,
            0.26,
            pad=(0.0, 0.0, 0.0, 0.0),
            valign="middle",
            paragraphs=[
                {
                    "text": "Fleet Vehicle Exterior Damage Detection | Air University Kamra (BSCS-F23 VII)",
                    "size": 8.5,
                    "color": C_TEXT_SUBTLE,
                    "space_after": 0,
                }
            ],
        )
        self.add_box(
            slide,
            rec,
            8.60,
            7.10,
            4.18,
            0.26,
            pad=(0.0, 0.0, 0.0, 0.0),
            valign="middle",
            paragraphs=[
                {
                    "text": "CustomCarDamageCNN (792,934 params) | December 2026",
                    "size": 8.5,
                    "color": C_TEXT_SUBTLE,
                    "align": "right",
                    "space_after": 0,
                }
            ],
        )

    def inject_ooxml_transitions_and_animations(self) -> None:
        """Apply ECMA-376 valid <p:transition> and <p:timing> trees onto every slide."""
        ns_p = "http://schemas.openxmlformats.org/presentationml/2006/main"

        def p_tag(local: str) -> str:
            return f"{{{ns_p}}}{local}"

        transition_map = {
            "fade": '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" advClick="1"><p:fade thruBlk="0"/></p:transition>',
            "push": '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" advClick="1"><p:push dir="r"/></p:transition>',
            "wipe": '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" advClick="1"><p:wipe dir="r"/></p:transition>',
            "cover": '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" advClick="1"><p:cover dir="r"/></p:transition>',
            "split": '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" advClick="1"><p:split orient="vert" dir="out"/></p:transition>',
            "comb": '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med" advClick="1"><p:comb orient="horz"/></p:transition>',
        }

        for slide, rec in zip(self.prs.slides, self.records):
            sld_el = slide._element
            # Remove any existing transition or timing
            for tag_name in ("p:transition", "p:timing"):
                existing = sld_el.find(qn(tag_name))
                if existing is not None:
                    sld_el.remove(existing)

            # Determine exact ECMA-376 insertion point: after clrMapOvr (or cSld)
            clr_map = sld_el.find(qn("p:clrMapOvr"))
            c_sld = sld_el.find(qn("p:cSld"))
            anchor = clr_map if clr_map is not None else c_sld
            insert_idx = list(sld_el).index(anchor) + 1

            trans_xml = transition_map[rec.transition_type]
            trans_el = etree.fromstring(trans_xml.encode("utf-8"))
            sld_el.insert(insert_idx, trans_el)
            insert_idx += 1

            # Build <p:timing> with unique positive cTn/@id per slide
            next_id = 1

            def alloc_id() -> str:
                nonlocal next_id
                val = str(next_id)
                next_id += 1
                return val

            timing_el = etree.Element(p_tag("timing"))
            tn_lst = etree.SubElement(timing_el, p_tag("tnLst"))

            par_root = etree.SubElement(tn_lst, p_tag("par"))
            c_root = etree.SubElement(
                par_root,
                p_tag("cTn"),
                id=alloc_id(),
                dur="indefinite",
                restart="never",
                nodeType="tmRoot",
            )
            root_children = etree.SubElement(c_root, p_tag("childTnLst"))

            seq_el = etree.SubElement(root_children, p_tag("seq"), concurrent="1", nextAc="seek")
            c_seq = etree.SubElement(seq_el, p_tag("cTn"), id=alloc_id(), dur="indefinite", nodeType="mainSeq")
            seq_children = etree.SubElement(c_seq, p_tag("childTnLst"))

            # Automatic trigger group on slide arrival (delay="0")
            par_grp = etree.SubElement(seq_children, p_tag("par"))
            c_grp = etree.SubElement(par_grp, p_tag("cTn"), id=alloc_id(), fill="hold")
            grp_st = etree.SubElement(c_grp, p_tag("stCondLst"))
            etree.SubElement(grp_st, p_tag("cond"), delay="0")
            grp_children = etree.SubElement(c_grp, p_tag("childTnLst"))

            seen_spids: list[int] = []
            for spec in rec.anims:
                if spec.shape_id not in seen_spids:
                    seen_spids.append(spec.shape_id)

                par_slot = etree.SubElement(grp_children, p_tag("par"))
                c_slot = etree.SubElement(par_slot, p_tag("cTn"), id=alloc_id(), fill="hold")
                slot_st = etree.SubElement(c_slot, p_tag("stCondLst"))
                etree.SubElement(slot_st, p_tag("cond"), delay=str(spec.delay_ms))
                slot_children = etree.SubElement(c_slot, p_tag("childTnLst"))

                preset_id, preset_sub = self._preset_codes(spec.preset, spec.direction)
                par_fx = etree.SubElement(slot_children, p_tag("par"))
                c_fx = etree.SubElement(
                    par_fx,
                    p_tag("cTn"),
                    id=alloc_id(),
                    presetID=preset_id,
                    presetClass="entr",
                    presetSubtype=preset_sub,
                    fill="hold",
                    grpId="0",
                    nodeType=spec.node_type,
                )
                fx_st = etree.SubElement(c_fx, p_tag("stCondLst"))
                etree.SubElement(fx_st, p_tag("cond"), delay="0")
                fx_children = etree.SubElement(c_fx, p_tag("childTnLst"))

                spid_str = str(spec.shape_id)

                # 1. Set style.visibility = "visible"
                set_el = etree.SubElement(fx_children, p_tag("set"))
                set_bhvr = etree.SubElement(set_el, p_tag("cBhvr"))
                set_ctn = etree.SubElement(set_bhvr, p_tag("cTn"), id=alloc_id(), dur="1", fill="hold")
                set_st = etree.SubElement(set_ctn, p_tag("stCondLst"))
                etree.SubElement(set_st, p_tag("cond"), delay="0")
                set_tgt = etree.SubElement(set_bhvr, p_tag("tgtEl"))
                etree.SubElement(set_tgt, p_tag("spTgt"), spid=spid_str)
                set_attr = etree.SubElement(set_bhvr, p_tag("attrNameLst"))
                etree.SubElement(set_attr, p_tag("attrName")).text = "style.visibility"
                set_to = etree.SubElement(set_el, p_tag("to"))
                etree.SubElement(set_to, p_tag("strVal"), val="visible")

                # 2. Entrance motion behavior
                if spec.preset == "fade":
                    self._add_anim_effect(fx_children, p_tag, alloc_id, spid_str, "fade", spec.dur_ms)
                elif spec.preset == "wipe":
                    wipe_map = {
                        "left": "wipe(right)",
                        "right": "wipe(left)",
                        "bottom": "wipe(up)",
                        "top": "wipe(down)",
                    }
                    self._add_anim_effect(
                        fx_children,
                        p_tag,
                        alloc_id,
                        spid_str,
                        wipe_map.get(spec.direction, "wipe(right)"),
                        spec.dur_ms,
                    )
                elif spec.preset == "fly":
                    self._add_anim_effect(fx_children, p_tag, alloc_id, spid_str, "fade", 260)
                    if spec.direction in ("left", "right"):
                        start_x = "#ppt_x-0.06" if spec.direction == "left" else "#ppt_x+0.06"
                        self._add_anim_axis(
                            fx_children, p_tag, alloc_id, spid_str, "ppt_x", start_x, "#ppt_x", spec.dur_ms
                        )
                    else:
                        start_y = "#ppt_y+0.07" if spec.direction == "bottom" else "#ppt_y-0.07"
                        self._add_anim_axis(
                            fx_children, p_tag, alloc_id, spid_str, "ppt_y", start_y, "#ppt_y", spec.dur_ms
                        )
                elif spec.preset == "zoom":
                    self._add_anim_effect(fx_children, p_tag, alloc_id, spid_str, "fade", 300)
                    scl_el = etree.SubElement(fx_children, p_tag("animScale"), zoomContents="1")
                    scl_bhvr = etree.SubElement(scl_el, p_tag("cBhvr"))
                    etree.SubElement(
                        scl_bhvr,
                        p_tag("cTn"),
                        id=alloc_id(),
                        dur=str(spec.dur_ms),
                        decel="65000",
                        fill="hold",
                    )
                    scl_tgt = etree.SubElement(scl_bhvr, p_tag("tgtEl"))
                    etree.SubElement(scl_tgt, p_tag("spTgt"), spid=spid_str)
                    etree.SubElement(scl_el, p_tag("from"), x="88000", y="88000")
                    etree.SubElement(scl_el, p_tag("to"), x="100000", y="100000")

            # Sequence prevCondLst and nextCondLst after cTn
            prev_lst = etree.SubElement(seq_el, p_tag("prevCondLst"))
            prev_cond = etree.SubElement(prev_lst, p_tag("cond"), evt="onPrev", delay="0")
            etree.SubElement(etree.SubElement(prev_cond, p_tag("tgtEl")), p_tag("sldTgt"))

            next_lst = etree.SubElement(seq_el, p_tag("nextCondLst"))
            next_cond = etree.SubElement(next_lst, p_tag("cond"), evt="onNext", delay="0")
            etree.SubElement(etree.SubElement(next_cond, p_tag("tgtEl")), p_tag("sldTgt"))

            # Build list after tnLst
            bld_lst = etree.SubElement(timing_el, p_tag("bldLst"))
            for spid in seen_spids:
                etree.SubElement(bld_lst, p_tag("bldP"), spid=str(spid), grpId="0")

            sld_el.insert(insert_idx, timing_el)

    @staticmethod
    def _preset_codes(preset: str, direction: str) -> tuple[str, str]:
        if preset == "fade":
            return "10", "0"
        if preset == "zoom":
            return "23", "16"
        dir_sub = {"top": "1", "right": "2", "bottom": "4", "left": "8"}.get(direction, "4")
        if preset == "wipe":
            return "22", dir_sub
        return "2", dir_sub

    @staticmethod
    def _add_anim_effect(
        parent: etree._Element,
        p_tag: Any,
        alloc_id: Any,
        spid_str: str,
        filt: str,
        dur_ms: int,
    ) -> None:
        eff = etree.SubElement(parent, p_tag("animEffect"), transition="in", filter=filt)
        bhvr = etree.SubElement(eff, p_tag("cBhvr"))
        etree.SubElement(bhvr, p_tag("cTn"), id=alloc_id(), dur=str(dur_ms))
        tgt = etree.SubElement(bhvr, p_tag("tgtEl"))
        etree.SubElement(tgt, p_tag("spTgt"), spid=spid_str)

    @staticmethod
    def _add_anim_axis(
        parent: etree._Element,
        p_tag: Any,
        alloc_id: Any,
        spid_str: str,
        attr_name: str,
        start_formula: str,
        end_formula: str,
        dur_ms: int,
    ) -> None:
        anim = etree.SubElement(parent, p_tag("anim"), calcmode="lin", valueType="num")
        bhvr = etree.SubElement(anim, p_tag("cBhvr"))
        etree.SubElement(bhvr, p_tag("cTn"), id=alloc_id(), dur=str(dur_ms), decel="65000", fill="hold")
        tgt = etree.SubElement(bhvr, p_tag("tgtEl"))
        etree.SubElement(tgt, p_tag("spTgt"), spid=spid_str)
        attrs = etree.SubElement(bhvr, p_tag("attrNameLst"))
        etree.SubElement(attrs, p_tag("attrName")).text = attr_name
        tav_lst = etree.SubElement(anim, p_tag("tavLst"))
        t0 = etree.SubElement(tav_lst, p_tag("tav"), tm="0")
        etree.SubElement(etree.SubElement(t0, p_tag("val")), p_tag("strVal"), val=start_formula)
        t1 = etree.SubElement(tav_lst, p_tag("tav"), tm="100000")
        etree.SubElement(etree.SubElement(t1, p_tag("val")), p_tag("strVal"), val=end_formula)


# ---------------------------------------------------------------------------
# Slide Builders (1 through 9)
# ---------------------------------------------------------------------------


def build_slide_1(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="Title Slide",
        transition_type="fade",
        notes=(
            "Welcome to our Complex Computing Activity presentation on Fleet Vehicle Exterior Damage Detection. "
            "Built for Air University Kamra Campus BSCS-F23 (VII) under instructor Mustajab Hussain, this system "
            "combines a custom 792,934-parameter multi-label CNN trained from scratch, deterministic CPU Grad-CAM "
            "localization, weighted maintenance dispatch, a live Streamlit app, and Power BI reporting."
        ),
    )

    # Geometric right emerald panel
    db.add_box(slide, rec, 8.45, 0.0, 4.883333, 7.5, fill=C_FOREST, pad=(0.0, 0.0, 0.0, 0.0))
    db.add_box(slide, rec, 8.45, 0.0, 0.16, 7.5, fill=C_TEAL_BRIGHT, pad=(0.0, 0.0, 0.0, 0.0))
    db.add_box(slide, rec, 8.95, 0.45, 1.10, 0.08, fill=C_CORAL, pad=(0.0, 0.0, 0.0, 0.0), anim=("wipe", "left", 100, "withEffect"))

    db.add_box(
        slide,
        rec,
        8.95,
        0.62,
        3.95,
        0.34,
        pad=(0.0, 0.0, 0.0, 0.0),
        paragraphs=[
            {
                "text": "VERIFIED SYSTEM METRICS",
                "size": 10.0,
                "bold": True,
                "color": C_TEAL_LIGHT,
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 120, "withEffect"),
    )

    hero_stats = [
        ("792,934 params", "CustomCarDamageCNN from scratch (5 Conv2D blocks, 3.02 MB)", C_TEAL),
        ("8,000 images", "Fused CarDD + Kaggle 01-whole + Stanford Cars (5,616 / 1,610 / 774)", C_TEAL),
        ("96.75% clean acc", "387 / 400 intact test cars cleared; Macro F1 0.54 to 0.64", C_TEAL),
        ("End-to-end ops", "Grad-CAM bboxes, SQLite dispatch, Streamlit Cloud, Power BI", C_CORAL),
    ]
    for idx, (stat_val, stat_sub, stripe_hex) in enumerate(hero_stats):
        sy = 1.15 + idx * 1.44
        db.add_box(
            slide,
            rec,
            8.95,
            sy,
            3.92,
            1.24,
            fill=C_TEAL if stripe_hex == C_TEAL else "#7C2D12",
            border=C_TEAL_BRIGHT if stripe_hex == C_TEAL else C_CORAL,
            border_pt=1.2,
            rounded=True,
            radius_px=10.0,
            pad=(0.12, 0.16, 0.10, 0.16),
            valign="middle",
            paragraphs=[
                {"text": stat_val, "size": 18.0, "bold": True, "color": C_WHITE, "space_after": 3},
                {"text": stat_sub, "size": 10.0, "color": C_TEAL_LIGHT if stripe_hex == C_TEAL else C_CORAL_BG, "space_after": 0},
            ],
            anim=("fly", "right", 160 + idx * 90, "withEffect"),
        )

    # Left crisp white editorial area
    db.add_box(
        slide,
        rec,
        0.65,
        0.58,
        5.55,
        0.34,
        fill=C_MINT_TINT,
        border=C_TEAL,
        rounded=True,
        radius_px=6.0,
        valign="middle",
        pad=(0.02, 0.12, 0.02, 0.12),
        paragraphs=[
            {
                "text": "AIR UNIVERSITY, KAMRA CAMPUS | DEPARTMENT OF COMPUTER SCIENCE",
                "size": 9.5,
                "bold": True,
                "color": C_FOREST,
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 0, "withEffect"),
    )

    db.add_box(
        slide,
        rec,
        0.65,
        1.14,
        7.35,
        1.95,
        pad=(0.0, 0.0, 0.0, 0.0),
        paragraphs=[
            {
                "text": "Fleet vehicle exterior damage detection, maintenance triage, and live Power BI analytics",
                "size": 28.0,
                "bold": True,
                "color": C_CHARCOAL,
                "line_spacing": 1.12,
                "space_after": 0,
            }
        ],
        anim=("fly", "left", 80, "withEffect"),
    )

    db.add_box(
        slide,
        rec,
        0.65,
        3.16,
        7.35,
        0.95,
        fill=C_MINT_BG,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        valign="middle",
        pad=(0.10, 0.16, 0.10, 0.16),
        paragraphs=[
            {
                "text": "Data Science Lab Complex Computing Activity (CCA) | BSCS-F23 (VII), Fall 2026",
                "size": 12.0,
                "bold": True,
                "color": C_TEAL,
                "space_after": 4,
            },
            {
                "text": "Instructor: Mustajab Hussain (Lecturer, Department of Computer Science) | Submission: December 2026",
                "size": 11.0,
                "color": C_TEXT_BODY,
                "space_after": 0,
            },
        ],
        anim=("fly", "bottom", 180, "withEffect"),
    )

    db.add_box(
        slide,
        rec,
        0.65,
        4.32,
        7.35,
        0.26,
        pad=(0.0, 0.0, 0.0, 0.0),
        paragraphs=[{"text": "PROJECT TEAM MEMBERS", "size": 9.5, "bold": True, "color": C_TEAL, "space_after": 0}],
        anim=("fade", "center", 240, "withEffect"),
    )

    team_members = [
        ("Muhammad Abdullah", "235133"),
        ("Sarmad Irfan", "235124"),
        ("Zohaib Hassan", "235163"),
    ]
    for m_idx, (m_name, m_reg) in enumerate(team_members):
        mx = 0.65 + m_idx * 2.50
        db.add_box(
            slide,
            rec,
            mx,
            4.62,
            2.35,
            0.96,
            fill=C_WHITE,
            border=C_TEAL,
            border_pt=1.2,
            rounded=True,
            radius_px=8.0,
            valign="middle",
            pad=(0.08, 0.10, 0.08, 0.10),
            paragraphs=[
                {
                    "text": m_name,
                    "size": 11.5,
                    "bold": True,
                    "color": C_CHARCOAL,
                    "align": "center",
                    "space_after": 3,
                },
                {
                    "text": f"Reg No: {m_reg} | BSCS-F23 (VII)",
                    "size": 9.2,
                    "color": C_TEXT_MUTED,
                    "align": "center",
                    "space_after": 0,
                },
            ],
            anim=("fly", "bottom", 260 + m_idx * 80, "withEffect"),
        )

    db.add_box(
        slide,
        rec,
        0.65,
        5.84,
        7.35,
        0.92,
        fill=C_MINT_TINT,
        border=C_BORDER_STRONG,
        rounded=True,
        radius_px=8.0,
        valign="middle",
        pad=(0.10, 0.16, 0.10, 0.16),
        paragraphs=[
            {
                "runs": [
                    {"text": "GitHub Repository: ", "size": 11.0, "bold": True, "color": C_CHARCOAL},
                    {
                        "text": "https://github.com/AK-4O4/CNN-Car-Damage-Detection",
                        "size": 11.0,
                        "bold": True,
                        "color": C_TEAL,
                        "link": "https://github.com/AK-4O4/CNN-Car-Damage-Detection",
                    },
                ],
                "space_after": 4,
            },
            {
                "text": "Includes trained Keras model, Colab notebook, Streamlit app, Next.js + FastAPI stack, Power BI PBIP, and CCA report",
                "size": 9.5,
                "color": C_TEXT_MUTED,
                "space_after": 0,
            },
        ],
        anim=("wipe", "left", 40, "afterEffect"),
    )


def build_slide_2(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="Problem statement and CCA evidence",
        transition_type="push",
        notes=(
            "Manual yard inspections fail in two operational ways: safety hazards sit behind cosmetic scratches, "
            "and damage-only classifiers swamp coordinators with false alarms on clean cars. Below are the five "
            "Complex Computing Activity criteria, CCA1 through CCA5, backed by verified code and metrics."
        ),
    )
    db.add_header_footer(
        slide,
        rec,
        2,
        "02 / PROBLEM STATEMENT & CCA EVIDENCE",
        "Fleet maintenance bottleneck and CCA engineering evidence",
    )

    # Top problem bottleneck cards
    db.add_box(
        slide,
        rec,
        0.55,
        1.14,
        5.98,
        1.32,
        fill=C_CORAL_BG,
        border=C_CORAL,
        border_pt=1.2,
        rounded=True,
        radius_px=8.0,
        pad=(0.12, 0.16, 0.12, 0.22),
        valign="middle",
        paragraphs=[
            {"text": "Problem 1: Delayed roadworthiness triage", "size": 13.0, "bold": True, "color": C_CORAL, "space_after": 4},
            {
                "text": "Manual yard checklists log cosmetic paint scratches alongside urgent hazards (tire_flat, glass_shatter, lamp_broken) without severity weighting.",
                "size": 10.5,
                "color": C_CHARCOAL,
                "space_after": 0,
            },
        ],
        anim=("fly", "left", 100, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        6.80,
        1.14,
        5.98,
        1.32,
        fill=C_MINT_BG,
        border=C_TEAL,
        border_pt=1.2,
        rounded=True,
        radius_px=8.0,
        pad=(0.12, 0.16, 0.12, 0.22),
        valign="middle",
        paragraphs=[
            {"text": "Problem 2: False alarms on intact fleet vehicles", "size": 13.0, "bold": True, "color": C_TEAL, "space_after": 4},
            {
                "text": "Classifiers trained solely on damaged car photos trigger false maintenance tickets on clean vehicles, wasting technician and coordinator review hours.",
                "size": 10.5,
                "color": C_CHARCOAL,
                "space_after": 0,
            },
        ],
        anim=("fly", "right", 140, "withEffect"),
    )

    cca_top = [
        (
            "CCA1 | Resource diversity",
            "3 data sources and 4 runtimes",
            "Fuses CarDD, Kaggle 01-whole, and Stanford Cars (8,000 images) across Colab T4 mixed_float16 GPU, CPU inference, SQLite, dual web apps, and Power BI.",
            C_TEAL,
        ),
        (
            "CCA2 | Trade-offs",
            "Thresholds and Windows CPU speed",
            "Val-only tuning lifts Macro F1 0.54 to 0.64 at 96.75% clean accuracy. Stripping augmentation and padding batch=1 to 2 removes oneDNN Conv2D slowdowns.",
            C_CORAL,
        ),
        (
            "CCA3 | Innovation",
            "Grad-CAM, triage, and M guards",
            "Multi-tier activation_4 Grad-CAM on classification CNN, weighted road-safety tiers (0 to 100), and typed Power Query #table guards for empty JSON.",
            C_TEAL,
        ),
    ]
    for idx, (badge, head, body, accent) in enumerate(cca_top):
        cx = 0.55 + idx * 4.155
        db.add_box(
            slide,
            rec,
            cx,
            2.66,
            3.92,
            2.04,
            fill=C_WHITE,
            border=accent,
            border_pt=1.2,
            rounded=True,
            radius_px=8.0,
            pad=(0.14, 0.16, 0.12, 0.16),
            paragraphs=[
                {"text": badge, "size": 10.0, "bold": True, "color": accent, "space_after": 4},
                {"text": head, "size": 13.0, "bold": True, "color": C_CHARCOAL, "space_after": 6},
                {"text": body, "size": 10.2, "color": C_TEXT_BODY, "line_spacing": 1.15, "space_after": 0},
            ],
            anim=("fly", "bottom", 200 + idx * 90, "withEffect"),
        )

    cca_bottom = [
        (
            "CCA4 | Wider impacts",
            "Safety-first triage, local privacy, and honest error reporting",
            "Prioritizes tire_flat and glass_shatter hazards first, runs 100% locally without external prediction APIs, keeps Grad-CAM plus printable work orders for human sign-off, and reports crack precision limits openly.",
            C_FOREST,
        ),
        (
            "CCA5 | New experience",
            "Bridging notebook training to operational analytics",
            "Enforces identical 256x256 resize_with_pad parity across tf.data and PIL, shares a 5-table SQLite dispatch store between FastAPI and Streamlit Cloud, and builds PBIR/TMSL Power BI models in code.",
            C_TEAL,
        ),
    ]
    for idx, (badge, head, body, accent) in enumerate(cca_bottom):
        cx = 0.55 + idx * 6.25
        db.add_box(
            slide,
            rec,
            cx,
            4.88,
            5.98,
            1.96,
            fill=C_MINT_BG,
            border=accent,
            border_pt=1.2,
            rounded=True,
            radius_px=8.0,
            pad=(0.14, 0.18, 0.12, 0.18),
            paragraphs=[
                {"text": badge, "size": 10.0, "bold": True, "color": accent, "space_after": 4},
                {"text": head, "size": 13.0, "bold": True, "color": C_CHARCOAL, "space_after": 6},
                {"text": body, "size": 10.5, "color": C_TEXT_BODY, "line_spacing": 1.15, "space_after": 0},
            ],
            anim=("fly", "bottom", 460 + idx * 80, "withEffect"),
        )


def build_slide_3(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="Dataset fusion and EDA",
        transition_type="wipe",
        notes=(
            "We fused 4,000 CarDD multi-label damaged images with 4,000 intact exterior vehicles sourced from "
            "Kaggle 01-whole (991) and Stanford Cars (3,009). Every image passes through 256x256 resize_with_pad "
            "so tires and headlamps never warp, while test support ranges from 183 scratches down to 31 flat tires."
        ),
    )
    db.add_header_footer(
        slide,
        rec,
        3,
        "03 / DATASET FUSION & EDA",
        "8,000 fused images, aspect-safe padding, and 5.9:1 class imbalance",
    )

    # Left column KPIs (3 compact cards)
    kpis = [
        ("8,000", "Total images", 0.55, 1.44, C_FOREST, C_WHITE, C_TEAL_LIGHT, 18.0),
        ("5,616 / 1,610 / 774", "Train / Val / Test", 2.11, 1.94, C_MINT_BG, C_TEAL, C_TEXT_MUTED, 11.0),
        ("5.9 : 1", "Scratch vs tire_flat", 4.17, 1.42, C_CORAL_BG, C_CORAL, C_TEXT_MUTED, 18.0),
    ]
    for idx, (val, lbl, kx, kw, bg_hex, val_hex, lbl_hex, v_sz) in enumerate(kpis):
        db.add_box(
            slide,
            rec,
            kx,
            1.16,
            kw,
            1.02,
            fill=bg_hex,
            border=C_TEAL if bg_hex == C_MINT_BG else (C_CORAL if bg_hex == C_CORAL_BG else None),
            rounded=True,
            radius_px=8.0,
            valign="middle",
            pad=(0.06, 0.06, 0.06, 0.06),
            paragraphs=[
                {
                    "text": val,
                    "size": v_sz,
                    "bold": True,
                    "color": val_hex,
                    "align": "center",
                    "space_after": 3,
                },
                {"text": lbl, "size": 9.0, "bold": True, "color": lbl_hex, "align": "center", "space_after": 0},
            ],
            anim=("zoom", "center", 80 + idx * 70, "withEffect"),
        )

    # Left column detail cards
    db.add_box(
        slide,
        rec,
        0.55,
        2.34,
        5.04,
        1.48,
        fill=C_MINT_BG,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        pad=(0.12, 0.16, 0.10, 0.16),
        paragraphs=[
            {"text": "Multi-source dataset fusion (50% damaged / 50% clean)", "size": 12.0, "bold": True, "color": C_FOREST, "space_after": 5},
            {
                "text": "CarDD COCO contributes 4,000 damaged vehicles across 6 classes (2,816 train, 810 val, 374 test). Intact exteriors combine 991 Kaggle 01-whole street cars with 3,009 Stanford Cars images.",
                "size": 10.2,
                "color": C_TEXT_BODY,
                "line_spacing": 1.15,
                "space_after": 0,
            },
        ],
        anim=("fly", "left", 180, "withEffect"),
    )

    db.add_box(
        slide,
        rec,
        0.55,
        3.96,
        5.04,
        1.46,
        fill=C_WHITE,
        border=C_TEAL,
        border_pt=1.2,
        rounded=True,
        radius_px=8.0,
        pad=(0.12, 0.16, 0.10, 0.16),
        paragraphs=[
            {"text": "256x256 resize_with_pad and train-only augmentation", "size": 12.0, "bold": True, "color": C_TEAL, "space_after": 5},
            {
                "text": "Pixel values scale to [0, 1] and pad cleanly with tf.image.resize_with_pad to avoid stretching tires or lights. Flips, rotation (0.08), zoom (0.15), brightness, and contrast run on train split only.",
                "size": 10.2,
                "color": C_TEXT_BODY,
                "line_spacing": 1.15,
                "space_after": 0,
            },
        ],
        anim=("fly", "left", 260, "withEffect"),
    )

    db.add_box(
        slide,
        rec,
        0.55,
        5.56,
        5.04,
        1.32,
        fill=C_CORAL_BG,
        border=C_CORAL,
        border_pt=1.2,
        rounded=True,
        radius_px=8.0,
        pad=(0.12, 0.16, 0.10, 0.16),
        paragraphs=[
            {"text": "Domain shift and minority texture finding", "size": 11.5, "bold": True, "color": C_CORAL, "space_after": 4},
            {
                "text": "Test support drops from 183 scratches and 157 dents to 48 cracks and 31 flat tires. Downscaling full-car photos to 256x256 softens thin crack lines.",
                "size": 10.0,
                "color": C_CHARCOAL,
                "line_spacing": 1.15,
                "space_after": 0,
            },
        ],
        anim=("fly", "bottom", 340, "withEffect"),
    )

    # Right column: EDA chart + verified split table
    db.add_box(
        slide,
        rec,
        5.82,
        1.16,
        6.96,
        3.62,
        fill=C_WHITE,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        anim=("zoom", "center", 200, "withEffect"),
    )
    db.add_image_fit(
        slide,
        rec,
        ASSETS_DIR / "eda_class_distribution.png",
        5.92,
        1.22,
        6.76,
        3.16,
        anim=("zoom", "center", 200, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        5.92,
        4.42,
        6.76,
        0.30,
        pad=(0.0, 0.04, 0.0, 0.04),
        valign="middle",
        paragraphs=[
            {
                "text": "Figure 1: Dataset split balance (left) and 6-class test support imbalance across 555 labels (right).",
                "size": 9.0,
                "color": C_TEXT_MUTED,
                "align": "center",
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 260, "withEffect"),
    )

    db.add_table(
        slide,
        rec,
        5.82,
        4.92,
        6.96,
        1.96,
        col_widths=[1.76, 1.65, 2.25, 1.30],
        headers=["Dataset Split", "Damaged (CarDD)", "Undamaged (Kaggle + Stanford)", "Total Images"],
        rows=[
            ["Train (70.2%)", "2,816", "2,800", "5,616"],
            ["Validation (20.1%)", "810", "800", "1,610"],
            ["Held-Out Test (9.7%)", "374", "400", "774"],
            ["Combined Corpus", "4,000 (50%)", "4,000 (50%)", "8,000"],
        ],
        font_size=10.0,
        anim=("fly", "bottom", 40, "afterEffect"),
    )


def build_slide_4(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="CustomCarDamageCNN and trade-offs",
        transition_type="cover",
        notes=(
            "CustomCarDamageCNN is built from scratch with 5 Conv2D blocks from 32 to 256 filters, totaling 792,934 "
            "parameters. Training uses label smoothing 0.05 and saves the best val_auc checkpoint at Epoch 34. At "
            "inference time we strip the augmentation block, lock training=False for exact repeatability, and pad single "
            "images to batch 2 so Windows oneDNN runs fast."
        ),
    )
    db.add_header_footer(
        slide,
        rec,
        4,
        "04 / MODEL ARCHITECTURE & TRADE-OFFS",
        "CustomCarDamageCNN pipeline and deterministic inference design",
    )

    # Top architecture container
    db.add_box(
        slide,
        rec,
        0.55,
        1.14,
        12.23,
        2.58,
        fill=C_MINT_BG,
        border=C_BORDER,
        rounded=True,
        radius_px=10.0,
        anim=("fade", "center", 60, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        0.75,
        1.24,
        11.83,
        0.32,
        pad=(0.0, 0.0, 0.0, 0.0),
        valign="middle",
        paragraphs=[
            {
                "runs": [
                    {"text": "5-Block Convolutional Pipeline  |  ", "size": 11.5, "bold": True, "color": C_FOREST},
                    {
                        "text": "792,934 total params (791,590 trainable, 1,344 non-trainable)  |  0 external pretrained weights",
                        "size": 10.5,
                        "color": C_TEXT_BODY,
                    },
                ],
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 80, "withEffect"),
    )

    blocks = [
        ("Input", "256x256x3\n[0,1] RGB\nTrain aug\nstripped live", C_CHARCOAL, C_WHITE),
        ("Block 1", "Conv2D 32\n3x3 + BN\nReLU + Pool\nDrop 0.15", C_TEAL, C_WHITE),
        ("Block 2", "Conv2D 64\n3x3 + BN\nReLU + Pool\nDrop 0.15", C_TEAL, C_WHITE),
        ("Block 3", "Conv2D 128\n3x3 + BN\nReLU + Pool\nDrop 0.15", C_TEAL, C_WHITE),
        ("Block 4", "Conv2D 192\n3x3 + BN\nReLU + Pool\nDrop 0.15", C_TEAL, C_WHITE),
        ("Block 5", "Conv2D 256\nactivation_4\nGrad-CAM\ntarget layer", C_FOREST, C_WHITE),
        ("Head", "GAP ->\nDense(128)\nDrop 0.4 ->\nSigmoid(6)", C_CORAL, C_WHITE),
    ]
    block_w = 1.48
    gap_w = 0.24
    start_x = 0.75
    for idx, (b_title, b_body, bg_hex, fg_hex) in enumerate(blocks):
        bx = start_x + idx * (block_w + gap_w)
        db.add_box(
            slide,
            rec,
            bx,
            1.66,
            block_w,
            1.86,
            fill=bg_hex,
            rounded=True,
            radius_px=8.0,
            valign="middle",
            pad=(0.08, 0.08, 0.08, 0.08),
            paragraphs=[
                {"text": b_title, "size": 12.0, "bold": True, "color": fg_hex, "align": "center", "space_after": 6},
                {"text": b_body, "size": 9.8, "color": C_TEAL_LIGHT if bg_hex in (C_TEAL, C_FOREST) else C_WHITE, "align": "center", "line_spacing": 1.18, "space_after": 0},
            ],
            anim=("wipe", "left", 120 + idx * 55, "withEffect"),
        )
        if idx < len(blocks) - 1:
            ax = bx + block_w + 0.03
            db.add_box(
                slide,
                rec,
                ax,
                2.44,
                0.18,
                0.30,
                pad=(0.0, 0.0, 0.0, 0.0),
                valign="middle",
                paragraphs=[{"text": ">", "size": 13.0, "bold": True, "color": C_TEAL, "align": "center", "space_after": 0}],
                anim=("fade", "center", 140 + idx * 55, "withEffect"),
            )

    # Bottom 3 engineering trade-off cards
    tradeoffs = [
        (
            "Loss and training schedule",
            "BinaryCrossentropy(label_smoothing=0.05)",
            "Trained with Adam (lr 1e-3), ReduceLROnPlateau (0.5x, patience 3), and EarlyStopping (patience 8). ModelCheckpoint saved best val_auc 0.9308 at Epoch 34; EarlyStopping halted at Epoch 38 (best val_loss Epoch 30).",
            C_TEAL,
        ),
        (
            "Validation-only threshold tuning",
            "No test leakage across 1,610 val images",
            "Swept thresholds 0.15 to 0.73 (step 0.02) strictly on val_ds before testing once on 774 held-out images. Saved cutoffs: dent 0.25, scratch 0.19, crack 0.21, glass_shatter 0.73, lamp_broken 0.33, tire_flat 0.41.",
            C_CORAL,
        ),
        (
            "Deterministic inference and CPU fix",
            "Stripping augmentation + batch >= 2 padding",
            "Production load_model(..., compile=False) strips the training-only \"augmentation\" block and forces training=False (max_abs_diff == 0.0). Single images duplicate to batch=2 and slice back to avoid Windows oneDNN slowdowns.",
            C_FOREST,
        ),
    ]
    for idx, (t_head, t_sub, t_body, border_hex) in enumerate(tradeoffs):
        tx = 0.55 + idx * 4.155
        db.add_box(
            slide,
            rec,
            tx,
            3.92,
            3.92,
            2.94,
            fill=C_WHITE,
            border=border_hex,
            border_pt=1.3,
            rounded=True,
            radius_px=8.0,
            pad=(0.16, 0.18, 0.14, 0.18),
            paragraphs=[
                {"text": t_head, "size": 13.0, "bold": True, "color": C_CHARCOAL, "space_after": 3},
                {"text": t_sub, "size": 10.0, "bold": True, "color": border_hex, "space_after": 8},
                {"text": t_body, "size": 10.3, "color": C_TEXT_BODY, "line_spacing": 1.18, "space_after": 0},
            ],
            anim=("fly", "bottom", 460 + idx * 80, "withEffect"),
        )


def build_slide_5(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="End-to-end system workflow",
        transition_type="split",
        notes=(
            "This slide shows the full 6-stage pipeline from dataset curation and Colab training through live "
            "Streamlit batch ingestion, deterministic CNN scoring with activation_4 Grad-CAM overlays, automated "
            "SQLite dispatch tickets, and Power BI live star-schema refresh."
        ),
    )
    db.add_header_footer(
        slide,
        rec,
        5,
        "05 / END-TO-END SYSTEM WORKFLOW",
        "Operational workflow from vehicle upload to Power BI analytics",
    )

    # Large workflow diagram box
    db.add_box(
        slide,
        rec,
        0.55,
        1.14,
        12.23,
        4.18,
        fill=C_WHITE,
        border=C_BORDER,
        rounded=True,
        radius_px=10.0,
        anim=("zoom", "center", 100, "withEffect"),
    )
    db.add_image_fit(
        slide,
        rec,
        ASSETS_DIR / "workflow_diagram.png",
        0.67,
        1.22,
        11.99,
        4.02,
        anim=("zoom", "center", 100, "withEffect"),
    )

    strips = [
        ("01  Upload", "Multi-image or ZIP upload with editable vehicle plate, fleet group, and mileage rows.", C_TEAL),
        ("02  CNN + Grad-CAM", "Deterministic 256x256 inference plus activation_4 Grad-CAM heatmaps and >= 0.45 boxes.", C_TEAL_BRIGHT),
        ("03  Dispatch", "Critical and High findings auto-create SQLite dispatch rows, audit logs, and HTML work orders.", C_CORAL),
        ("04  Power BI", "4 FastAPI JSON tables and offline CSV metrics refresh Power BI Desktop star-schema visuals.", C_FOREST),
    ]
    for idx, (s_title, s_body, accent) in enumerate(strips):
        sx = 0.55 + idx * 3.105
        db.add_box(
            slide,
            rec,
            sx,
            5.48,
            2.91,
            1.42,
            fill=C_MINT_BG,
            border=accent,
            border_pt=1.2,
            rounded=True,
            radius_px=8.0,
            pad=(0.10, 0.14, 0.10, 0.14),
            paragraphs=[
                {"text": s_title, "size": 12.0, "bold": True, "color": accent if accent != C_TEAL_BRIGHT else C_TEAL, "space_after": 5},
                {"text": s_body, "size": 9.8, "color": C_TEXT_BODY, "line_spacing": 1.15, "space_after": 0},
            ],
            anim=("fly", "bottom", 280 + idx * 90, "withEffect"),
        )


def build_slide_6(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="Live working app and Grad-CAM forensics",
        transition_type="push",
        notes=(
            "Both Streamlit Cloud and our Next.js plus FastAPI stack share the exact same backend inference and SQLite "
            "dispatch logic. Coordinators compare the original photo against the activation_4 Grad-CAM overlay, inspect "
            "probabilities against tuned thresholds, and triage vehicles across five weighted safety priority tiers."
        ),
    )
    db.add_header_footer(
        slide,
        rec,
        6,
        "06 / LIVE WORKING APP & GRAD-CAM FORENSICS",
        "Streamlit forensics, Repair Dispatch queue, and safety priority tiers",
    )

    # Left UI screenshot card
    db.add_box(
        slide,
        rec,
        0.55,
        1.14,
        5.98,
        4.10,
        fill=C_WHITE,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        anim=("fly", "left", 100, "withEffect"),
    )
    db.add_image_fit(
        slide,
        rec,
        ASSETS_DIR / "ui_streamlit_gradcam.png",
        0.65,
        1.20,
        5.78,
        3.62,
        anim=("fly", "left", 100, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        0.65,
        4.84,
        5.78,
        0.34,
        pad=(0.0, 0.06, 0.0, 0.06),
        valign="middle",
        paragraphs=[
            {
                "text": "Inspections & Grad-CAM: VEH-003 Critical (93.6) side-by-side overlay and bounding boxes",
                "size": 9.5,
                "bold": True,
                "color": C_TEAL,
                "align": "center",
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 160, "withEffect"),
    )

    # Right UI screenshot card
    db.add_box(
        slide,
        rec,
        6.80,
        1.14,
        5.98,
        4.10,
        fill=C_WHITE,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        anim=("fly", "right", 140, "withEffect"),
    )
    db.add_image_fit(
        slide,
        rec,
        ASSETS_DIR / "ui_streamlit_dispatch.png",
        6.90,
        1.20,
        5.78,
        3.62,
        anim=("fly", "right", 140, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        6.90,
        4.84,
        5.78,
        0.34,
        pad=(0.0, 0.06, 0.0, 0.06),
        valign="middle",
        paragraphs=[
            {
                "text": "Repair Dispatch: priority queue, mechanic assignment, HTML work orders, and audit log",
                "size": 9.5,
                "bold": True,
                "color": C_TEAL,
                "align": "center",
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 200, "withEffect"),
    )

    # Bottom weighted priority strip
    db.add_box(
        slide,
        rec,
        0.55,
        5.38,
        12.23,
        1.54,
        fill=C_MINT_BG,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        anim=("fade", "center", 240, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        0.72,
        5.44,
        11.90,
        0.34,
        pad=(0.0, 0.0, 0.0, 0.0),
        valign="middle",
        paragraphs=[
            {
                "runs": [
                    {"text": "Weighted severity (0 to 100): ", "size": 10.0, "bold": True, "color": C_FOREST},
                    {
                        "text": "tire_flat 45, glass_shatter 42, lamp_broken 32, crack 24, dent 20, scratch 10  |  scaled by (0.65 + 0.35 * prob) + 8 per extra class",
                        "size": 9.8,
                        "color": C_TEXT_BODY,
                    },
                ],
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 260, "withEffect"),
    )

    tiers = [
        ("Critical", "Score >= 60, tire_flat,\nglass_shatter, or 3+ hits", C_RED_BG, C_RED),
        ("High", "Score >= 35, lamp_broken,\nor 2 detected classes", C_CORAL_BG, C_CORAL),
        ("Medium", "Score 18.0 to 34.9\n(single minor panel hit)", C_AMBER_BG, C_AMBER),
        ("Low", "Score 0.1 to 17.9\n(light scratch only)", C_MINT_TINT, C_TEAL),
        ("No Damage", "0 classes above threshold\n(cleared for service)", C_WHITE, C_TEXT_MUTED),
    ]
    for idx, (t_name, t_rule, t_bg, t_fg) in enumerate(tiers):
        tx = 0.72 + idx * 2.40
        db.add_box(
            slide,
            rec,
            tx,
            5.84,
            2.28,
            0.94,
            fill=t_bg,
            border=t_fg,
            border_pt=1.2,
            rounded=True,
            radius_px=6.0,
            valign="middle",
            pad=(0.05, 0.08, 0.05, 0.08),
            paragraphs=[
                {"text": t_name, "size": 11.0, "bold": True, "color": t_fg, "align": "center", "space_after": 2},
                {"text": t_rule, "size": 8.6, "color": C_CHARCOAL, "align": "center", "line_spacing": 1.12, "space_after": 0},
            ],
            anim=("fly", "bottom", 300 + idx * 60, "withEffect"),
        )


def build_slide_7(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="Evaluation results and error analysis",
        transition_type="wipe",
        notes=(
            "Evaluating once on the 774 held-out test images, validation-tuned thresholds raise Macro F1 from 0.54 to "
            "0.64 and Micro Recall from 0.54 to 0.82 while keeping clean-car accuracy at 96.75% (387 out of 400). "
            "Our error analysis explains why crack reaches only 0.30 F1 and why distant wide shots miss small damage."
        ),
    )
    db.add_header_footer(
        slide,
        rec,
        7,
        "07 / EVALUATION RESULTS & ERROR ANALYSIS",
        "Held-out test results (774 images) and honest error analysis",
    )

    kpis = [
        ("Macro F1: 0.54 to 0.64", "+0.10 unweighted F1 across 6 classes", C_FOREST, C_WHITE, C_TEAL_LIGHT),
        ("Micro Recall: 0.54 to 0.82", "+0.28 damage detection coverage", C_TEAL, C_WHITE, C_TEAL_LIGHT),
        ("Clean Car Acc: 96.75%", "387 / 400 intact test cars cleared", C_MINT_BG, C_TEAL, C_TEXT_MUTED),
        ("Top F1: tire_flat 0.85", "glass_shatter 0.78 | scratch 0.72", C_CORAL_BG, C_CORAL, C_TEXT_MUTED),
    ]
    for idx, (k_val, k_sub, k_bg, k_fg, k_sub_fg) in enumerate(kpis):
        kx = 0.55 + idx * 3.105
        db.add_box(
            slide,
            rec,
            kx,
            1.14,
            2.91,
            0.94,
            fill=k_bg,
            border=C_TEAL if k_bg == C_MINT_BG else (C_CORAL if k_bg == C_CORAL_BG else None),
            rounded=True,
            radius_px=8.0,
            valign="middle",
            pad=(0.06, 0.10, 0.06, 0.10),
            paragraphs=[
                {"text": k_val, "size": 14.0, "bold": True, "color": k_fg, "align": "center", "space_after": 2},
                {"text": k_sub, "size": 9.0, "color": k_sub_fg, "align": "center", "space_after": 0},
            ],
            anim=("zoom", "center", 80 + idx * 60, "withEffect"),
        )

    # Left chart: training curves
    db.add_box(
        slide,
        rec,
        0.55,
        2.22,
        6.16,
        3.46,
        fill=C_WHITE,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        anim=("fly", "left", 220, "withEffect"),
    )
    db.add_image_fit(
        slide,
        rec,
        ASSETS_DIR / "training_curves.png",
        0.67,
        2.44,
        5.92,
        2.76,
        anim=("fly", "left", 220, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        0.67,
        5.28,
        5.92,
        0.34,
        pad=(0.0, 0.04, 0.0, 0.04),
        valign="middle",
        paragraphs=[
            {
                "text": "Loss & multi-label AUC across 38 epochs (ModelCheckpoint saved best val_auc 0.9308 at Epoch 34)",
                "size": 9.0,
                "color": C_TEXT_MUTED,
                "align": "center",
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 280, "withEffect"),
    )

    # Right chart: F1 lift
    db.add_box(
        slide,
        rec,
        6.91,
        2.22,
        5.87,
        3.46,
        fill=C_WHITE,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        anim=("fly", "right", 260, "withEffect"),
    )
    db.add_image_fit(
        slide,
        rec,
        ASSETS_DIR / "f1_threshold_lift.png",
        7.01,
        2.28,
        5.67,
        2.98,
        anim=("fly", "right", 260, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        7.01,
        5.28,
        5.67,
        0.34,
        pad=(0.0, 0.04, 0.0, 0.04),
        valign="middle",
        paragraphs=[
            {
                "text": "Default 0.50 vs val-tuned test F1: crack 0.00 to 0.30, dent 0.53 to 0.64, lamp_broken 0.44 to 0.57",
                "size": 9.0,
                "color": C_TEXT_MUTED,
                "align": "center",
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 320, "withEffect"),
    )

    # Bottom honest error analysis banner
    db.add_box(
        slide,
        rec,
        0.55,
        5.80,
        12.23,
        1.12,
        fill=C_CORAL_BG,
        border=C_CORAL,
        border_pt=1.3,
        rounded=True,
        radius_px=8.0,
        valign="middle",
        pad=(0.10, 0.16, 0.10, 0.18),
        paragraphs=[
            {
                "text": "Honest limitation: crack minority class (0.30 F1) and wide-shot framing misses",
                "size": 11.0,
                "bold": True,
                "color": C_CORAL,
                "space_after": 3,
            },
            {
                "text": "With 48 test labels and narrow edge textures blurred by 256x256 padding, crack scores 0.00 F1 at 0.50 cutoff and reaches 0.30 F1 (0.21 precision, 0.54 recall) at 0.21 cutoff. Distant full-vehicle views (VEH-101 glass_shatter, VEH-105 bumper_crack) can also fall below threshold unless cropped closer.",
                "size": 9.8,
                "color": C_CHARCOAL,
                "line_spacing": 1.14,
                "space_after": 0,
            },
        ],
        anim=("fly", "bottom", 40, "afterEffect"),
    )


def build_slide_8(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="Power BI dashboard and CCA2 trade-off",
        transition_type="comb",
        notes=(
            "Our Power BI semantic model connects live to four FastAPI JSON endpoints in a star schema with 9 DAX "
            "measures and empty-array #table guards. Comparing the earlier CarDD-only baseline screenshot (8 of 8 "
            "flagged, avg severity 78.84) against best_cardd_cnn.keras (4 of 8 damaged, avg severity 27.2) shows why "
            "clean-car fusion fixed the false-positive bottleneck."
        ),
    )
    db.add_header_footer(
        slide,
        rec,
        8,
        "08 / POWER BI DASHBOARD & CCA2 TRADE-OFF",
        "Star-schema analytics and baseline vs updated model comparison",
    )

    # Left Power BI screenshot frame
    db.add_box(
        slide,
        rec,
        0.55,
        1.14,
        7.06,
        5.76,
        fill=C_WHITE,
        border=C_BORDER,
        rounded=True,
        radius_px=8.0,
        anim=("fly", "left", 100, "withEffect"),
    )
    db.add_image_fit(
        slide,
        rec,
        ASSETS_DIR / "powerbi_dashboard.png",
        0.67,
        1.24,
        6.82,
        4.96,
        anim=("fly", "left", 100, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        0.67,
        6.28,
        6.82,
        0.52,
        fill=C_MINT_BG,
        rounded=True,
        radius_px=6.0,
        valign="middle",
        pad=(0.04, 0.12, 0.04, 0.12),
        paragraphs=[
            {
                "text": "Power BI Desktop capture from the earlier CarDD-only baseline model: 8 of 8 test vehicles flagged (7 Critical, 1 High), Avg Severity 78.84.",
                "size": 9.3,
                "color": C_TEXT_BODY,
                "align": "center",
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 180, "withEffect"),
    )

    # Right top: Star schema summary
    db.add_box(
        slide,
        rec,
        7.82,
        1.14,
        4.96,
        2.28,
        fill=C_MINT_BG,
        border=C_TEAL,
        border_pt=1.2,
        rounded=True,
        radius_px=8.0,
        pad=(0.12, 0.16, 0.10, 0.16),
        paragraphs=[
            {"text": "4-Table Power BI Star Schema & Guard", "size": 12.5, "bold": True, "color": C_FOREST, "space_after": 6},
            {"text": "Batches (1) -> Inspections (*) -> DamageDetections (*) and RepairDispatches (*) via FastAPI JSON feeds.", "size": 9.9, "color": C_TEXT_BODY, "space_after": 4},
            {"text": "9 DAX measures track Damage Rate %, Avg Severity Score, Critical Vehicles, and Open Dispatches.", "size": 9.9, "color": C_TEXT_BODY, "space_after": 4},
            {"text": "Power Query M returns typed #table schemas when FastAPI sends [], preventing refresh errors on empty DBs.", "size": 9.9, "color": C_TEXT_BODY, "space_after": 0},
        ],
        anim=("fly", "right", 160, "withEffect"),
    )

    # Right bottom: CCA2 comparison card + table
    db.add_box(
        slide,
        rec,
        7.82,
        3.58,
        4.96,
        3.32,
        fill=C_WHITE,
        border=C_CORAL,
        border_pt=1.2,
        rounded=True,
        radius_px=8.0,
        pad=(0.12, 0.14, 0.10, 0.14),
        paragraphs=[
            {"text": "CCA2 Trade-Off: Baseline vs Updated Model", "size": 12.0, "bold": True, "color": C_CORAL, "space_after": 2},
            {"text": "Same 8 vehicles in test_car_images/ across both checkpoints", "size": 9.2, "color": C_TEXT_MUTED, "space_after": 0},
        ],
        anim=("fly", "bottom", 260, "withEffect"),
    )
    db.add_table(
        slide,
        rec,
        7.96,
        4.18,
        4.68,
        2.56,
        col_widths=[1.28, 1.70, 1.70],
        headers=["Metric", "CarDD Baseline", "best_cardd_cnn"],
        rows=[
            ["Damaged / 8", "8 / 8 flagged\n(7 Crit, 1 High)", "4 / 8 damaged\n(2 Crit, 2 High)"],
            ["Clean Cars\n(VEH-107, 108)", "False-flagged at\n100.0 severity", "Cleared at 0.0\n(No Damage)"],
            ["Avg Severity", "78.84", "27.2"],
            ["Operational\nTrade-off", "High clean-car\nfalse alarms", "Zero clean false\nalerts; wide-shot miss"],
        ],
        font_size=9.2,
        header_bg=C_FOREST,
        anim=("fly", "bottom", 40, "afterEffect"),
    )


def build_slide_9(db: DeckBuilder) -> None:
    slide, rec = db.new_slide(
        title="Conclusion, future work, and links",
        transition_type="cover",
        notes=(
            "In summary, fusing 4,000 intact cars cut clean-car false positives down to 3.25%, validation tuning lifted "
            "Macro F1 from 0.54 to 0.64, and the full Grad-CAM, dispatch, and Power BI pipeline operates end to end. "
            "Next steps focus on crack oversampling or 512px tiling, pretrained backbone benchmarking, and edge TFLite."
        ),
    )
    db.add_header_footer(
        slide,
        rec,
        9,
        "09 / CONCLUSION, FUTURE WORK & LINKS",
        "Takeaways, realistic next iterations, and project links",
    )

    # Column 1: 3 takeaways
    db.add_box(
        slide,
        rec,
        0.55,
        1.14,
        4.04,
        0.38,
        fill=C_TEAL,
        rounded=True,
        radius_px=6.0,
        valign="middle",
        pad=(0.04, 0.12, 0.04, 0.12),
        paragraphs=[{"text": "3 Verified Takeaways", "size": 12.0, "bold": True, "color": C_WHITE, "space_after": 0}],
        anim=("fade", "center", 60, "withEffect"),
    )
    takeaways = [
        ("1. Clean-car fusion removes noise", "Adding 4,000 intact vehicles reaches 96.75% test specificity (387/400) and clears VEH-107 and VEH-108 live."),
        ("2. Val tuning lifts detection recall", "Per-class cutoffs raise Micro Recall 0.54 to 0.82 and Macro F1 0.54 to 0.64 with zero test leakage."),
        ("3. Full-stack operational workflow", "Deterministic CPU inference, activation_4 Grad-CAM, SQLite work orders, Streamlit Cloud, and Power BI work together."),
    ]
    for idx, (tk_h, tk_b) in enumerate(takeaways):
        db.add_box(
            slide,
            rec,
            0.55,
            1.64 + idx * 1.78,
            4.04,
            1.62,
            fill=C_MINT_BG,
            border=C_BORDER,
            rounded=True,
            radius_px=8.0,
            valign="middle",
            pad=(0.10, 0.14, 0.10, 0.14),
            paragraphs=[
                {"text": tk_h, "size": 11.5, "bold": True, "color": C_FOREST, "space_after": 4},
                {"text": tk_b, "size": 10.0, "color": C_TEXT_BODY, "line_spacing": 1.16, "space_after": 0},
            ],
            anim=("fly", "left", 140 + idx * 80, "withEffect"),
        )

    # Column 2: 3 realistic next steps
    db.add_box(
        slide,
        rec,
        4.81,
        1.14,
        4.04,
        0.38,
        fill=C_CORAL,
        rounded=True,
        radius_px=6.0,
        valign="middle",
        pad=(0.04, 0.12, 0.04, 0.12),
        paragraphs=[{"text": "3 Realistic Next Steps", "size": 12.0, "bold": True, "color": C_WHITE, "space_after": 0}],
        anim=("fade", "center", 100, "withEffect"),
    )
    next_steps = [
        ("1. Crack oversampling and tiling", "Oversample the 48-sample crack class and evaluate 512x512 crops or focal loss to lift 0.30 F1."),
        ("2. Pretrained backbone benchmark", "Compare EfficientNetB0 or MobileNetV3 on the exact 8,000-image split to measure wide-shot damage recall."),
        ("3. Edge quantization and storage", "Export FP16/INT8 TFLite builds for depot tablets and pair Streamlit Cloud with persistent cloud storage."),
    ]
    for idx, (ns_h, ns_b) in enumerate(next_steps):
        db.add_box(
            slide,
            rec,
            4.81,
            1.64 + idx * 1.78,
            4.04,
            1.62,
            fill=C_WHITE,
            border=C_CORAL,
            border_pt=1.2,
            rounded=True,
            radius_px=8.0,
            valign="middle",
            pad=(0.10, 0.14, 0.10, 0.14),
            paragraphs=[
                {"text": ns_h, "size": 11.5, "bold": True, "color": C_CORAL, "space_after": 4},
                {"text": ns_b, "size": 10.0, "color": C_TEXT_BODY, "line_spacing": 1.16, "space_after": 0},
            ],
            anim=("fly", "bottom", 220 + idx * 80, "withEffect"),
        )

    # Column 3: Emerald links & artifacts panel
    db.add_box(
        slide,
        rec,
        9.07,
        1.14,
        3.71,
        5.68,
        fill=C_FOREST,
        rounded=True,
        radius_px=10.0,
        anim=("fly", "right", 280, "withEffect"),
    )
    db.add_box(
        slide,
        rec,
        9.27,
        1.32,
        3.31,
        0.34,
        pad=(0.0, 0.0, 0.0, 0.0),
        paragraphs=[{"text": "PROJECT LINKS & ARTIFACTS", "size": 10.5, "bold": True, "color": C_TEAL_LIGHT, "space_after": 0}],
        anim=("fade", "center", 320, "withEffect"),
    )

    db.add_box(
        slide,
        rec,
        9.27,
        1.74,
        3.31,
        1.22,
        fill=C_TEAL,
        border=C_TEAL_BRIGHT,
        rounded=True,
        radius_px=8.0,
        valign="middle",
        pad=(0.10, 0.12, 0.10, 0.12),
        paragraphs=[
            {"text": "GitHub Repository", "size": 11.0, "bold": True, "color": C_WHITE, "space_after": 4},
            {
                "text": "https://github.com/AK-4O4/CNN-Car-Damage-Detection",
                "size": 10.0,
                "bold": True,
                "color": C_TEAL_LIGHT,
                "link": "https://github.com/AK-4O4/CNN-Car-Damage-Detection",
                "space_after": 0,
            },
        ],
        anim=("zoom", "center", 360, "withEffect"),
    )

    db.add_box(
        slide,
        rec,
        9.27,
        3.10,
        3.31,
        1.14,
        fill=C_TEAL,
        border=C_TEAL_BRIGHT,
        rounded=True,
        radius_px=8.0,
        valign="middle",
        pad=(0.10, 0.12, 0.10, 0.12),
        paragraphs=[
            {"text": "Streamlit Community Cloud", "size": 11.0, "bold": True, "color": C_WHITE, "space_after": 4},
            {"text": "[Streamlit Live URL]", "size": 10.5, "bold": True, "color": C_CORAL_BG, "space_after": 2},
            {"text": "Entrypoint: streamlit_app.py (Python 3.11 / 3.12)", "size": 8.8, "color": C_TEAL_LIGHT, "space_after": 0},
        ],
        anim=("zoom", "center", 420, "withEffect"),
    )

    db.add_box(
        slide,
        rec,
        9.27,
        4.38,
        3.31,
        1.78,
        fill="#0A5C46",
        border=C_TEAL_BRIGHT,
        rounded=True,
        radius_px=8.0,
        valign="middle",
        pad=(0.10, 0.12, 0.10, 0.12),
        paragraphs=[
            {"text": "Delivered Files", "size": 10.5, "bold": True, "color": C_WHITE, "space_after": 4},
            {"text": "streamlit_app.py + backend/app/", "size": 9.2, "font": FONT_MONO, "color": C_TEAL_LIGHT, "space_after": 2},
            {"text": "colab/cardd_cnn_training.ipynb", "size": 9.2, "font": FONT_MONO, "color": C_TEAL_LIGHT, "space_after": 2},
            {"text": "powerbi/FleetDamageAnalytics.pbip", "size": 9.2, "font": FONT_MONO, "color": C_TEAL_LIGHT, "space_after": 2},
            {"text": "docs/CCA_Project_Report.pdf", "size": 9.2, "font": FONT_MONO, "color": C_TEAL_LIGHT, "space_after": 0},
        ],
        anim=("fade", "center", 40, "afterEffect"),
    )

    db.add_box(
        slide,
        rec,
        9.27,
        6.28,
        3.31,
        0.38,
        fill=C_CORAL,
        rounded=True,
        radius_px=6.0,
        valign="middle",
        pad=(0.04, 0.10, 0.04, 0.10),
        paragraphs=[
            {
                "text": "Air University Kamra | BSCS-F23 (VII) | Dec 2026",
                "size": 9.2,
                "bold": True,
                "color": C_WHITE,
                "align": "center",
                "space_after": 0,
            }
        ],
        anim=("fade", "center", 520, "withEffect"),
    )


# ---------------------------------------------------------------------------
# Matching 16:9 HTML Preview Generator
# ---------------------------------------------------------------------------


def _render_paragraphs_html(paragraphs: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for p_cfg in paragraphs:
        align = p_cfg.get("align", "left")
        sa = p_cfg.get("space_after", 3)
        sb = p_cfg.get("space_before", 0)
        ls = p_cfg.get("line_spacing", 1.15)
        runs = p_cfg.get("runs")
        if runs is None:
            runs = [
                {
                    "text": p_cfg.get("text", ""),
                    "size": p_cfg.get("size", 11),
                    "bold": p_cfg.get("bold", False),
                    "italic": p_cfg.get("italic", False),
                    "color": p_cfg.get("color", C_CHARCOAL),
                    "font": p_cfg.get("font", FONT_SANS),
                    "link": p_cfg.get("link"),
                    "underline": p_cfg.get("underline", False),
                }
            ]
        run_html: list[str] = []
        for r_cfg in runs:
            txt = html.escape(r_cfg["text"]).replace("\n", "<br/>")
            pt = r_cfg.get("size", 11)
            px = round(pt * 96.0 / 72.0, 2)
            fw = 700 if r_cfg.get("bold", False) else 400
            fs = "italic" if r_cfg.get("italic", False) else "normal"
            col = r_cfg.get("color", C_CHARCOAL)
            ff = f"'{FONT_MONO}', monospace" if r_cfg.get("font") == FONT_MONO else f"'{FONT_SANS}', system-ui, sans-serif"
            td = "underline" if (r_cfg.get("underline") or r_cfg.get("link")) else "none"
            style = f"font-size:{px}px;font-weight:{fw};font-style:{fs};color:{col};font-family:{ff};text-decoration:{td};"
            if r_cfg.get("link"):
                href = html.escape(r_cfg["link"], quote=True)
                run_html.append(f'<a href="{href}" target="_blank" rel="noopener" style="{style}">{txt}</a>')
            else:
                run_html.append(f'<span style="{style}">{txt}</span>')
        parts.append(
            f'<div style="text-align:{align};margin-top:{sb}pt;margin-bottom:{sa}pt;line-height:{ls};">'
            + "".join(run_html)
            + "</div>"
        )
    return "".join(parts)


def write_html_preview(records: list[SlideRecord], out_path: Path) -> None:
    slide_w_px = int(round(SLIDE_W_IN * PX_PER_IN))
    slide_h_px = int(round(SLIDE_H_IN * PX_PER_IN))

    slides_html: list[str] = []
    for rec in records:
        elems_html: list[str] = []
        for el in rec.elements:
            left = round(el.x * PX_PER_IN, 2)
            top = round(el.y * PX_PER_IN, 2)
            width = round(el.w * PX_PER_IN, 2)
            height = round(el.h * PX_PER_IN, 2)

            anim_cls = ""
            anim_style = ""
            if el.anim is not None:
                anim_cls = f" anim-in anim-{el.anim.preset}-{el.anim.direction}"
                anim_style = f"animation-delay:{el.anim.delay_ms}ms;"

            if el.kind == "rect":
                bg_css = f"background:{el.fill};" if el.fill else "background:transparent;"
                bd_css = f"border:{el.border_w:.2f}px solid {el.border};" if el.border else ""
                rad_css = f"border-radius:{el.radius:.1f}px;" if el.radius > 0 else ""
                pt_top = round(el.pad[0] * PX_PER_IN, 2)
                pt_right = round(el.pad[1] * PX_PER_IN, 2)
                pt_bottom = round(el.pad[2] * PX_PER_IN, 2)
                pt_left = round(el.pad[3] * PX_PER_IN, 2)
                jc = {"top": "flex-start", "middle": "center", "bottom": "flex-end"}[el.valign]
                inner = _render_paragraphs_html(el.paragraphs)
                elems_html.append(
                    f'<div class="el{anim_cls}" style="left:{left}px;top:{top}px;width:{width}px;height:{height}px;'
                    f"{bg_css}{bd_css}{rad_css}"
                    f"display:flex;flex-direction:column;justify-content:{jc};"
                    f"padding:{pt_top}px {pt_right}px {pt_bottom}px {pt_left}px;"
                    f'box-sizing:border-box;overflow:hidden;{anim_style}">{inner}</div>'
                )
            elif el.kind == "image" and el.img_rel:
                elems_html.append(
                    f'<img class="el{anim_cls}" src="{html.escape(el.img_rel, quote=True)}" alt="Slide {rec.index} visual" '
                    f'style="left:{left}px;top:{top}px;width:{width}px;height:{height}px;object-fit:contain;{anim_style}"/>'
                )
            elif el.kind == "table" and el.table_data:
                td = el.table_data
                px_font = round(td["font_size"] * 96.0 / 72.0, 2)
                cols_css = "".join(
                    f'<col style="width:{round(cw * PX_PER_IN, 2)}px;"/>' for cw in td["col_widths"]
                )
                ths = "".join(
                    f'<th style="background:{td["header_bg"]};color:#FFFFFF;font-weight:700;'
                    f'text-align:{"left" if ci == 0 else "center"};padding:5px 8px;border:1px solid {C_BORDER};">'
                    f"{html.escape(h)}</th>"
                    for ci, h in enumerate(td["headers"])
                )
                trs: list[str] = []
                for ri, row in enumerate(td["rows"]):
                    rbg = C_WHITE if ri % 2 == 0 else td["stripe_bg"]
                    tds = "".join(
                        f'<td style="background:{rbg};color:{C_CHARCOAL};font-weight:{700 if ci == 0 else 400};'
                        f'text-align:{"left" if ci == 0 else "center"};padding:5px 8px;border:1px solid {C_BORDER};">'
                        f'{html.escape(val).replace(chr(10), "<br/>")}</td>'
                        for ci, val in enumerate(row)
                    )
                    trs.append(f"<tr>{tds}</tr>")
                elems_html.append(
                    f'<div class="el{anim_cls}" style="left:{left}px;top:{top}px;width:{width}px;height:{height}px;{anim_style}">'
                    f'<table style="width:100%;height:100%;border-collapse:collapse;font-size:{px_font}px;">'
                    f"<colgroup>{cols_css}</colgroup><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>"
                )

        slides_html.append(
            f'<div class="slide-wrap" data-slide-wrap="{rec.index}">'
            f'<div class="slide-meta">Slide {rec.index} of {len(records)}: {html.escape(rec.title)} '
            f'<span class="trans-pill">Transition: {html.escape(rec.transition_type)}</span></div>'
            f'<section class="slide" id="slide-{rec.index}" data-slide="{rec.index}">'
            f'{"".join(elems_html)}'
            f"</section></div>"
        )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Fleet Vehicle Exterior Damage Detection | 9-Slide Preview</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 24px 0 48px 0;
    background: #E7ECEA;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    color: {C_CHARCOAL};
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 28px;
  }}
  .toolbar {{
    position: sticky;
    top: 10px;
    z-index: 50;
    background: #FFFFFF;
    border: 1px solid {C_BORDER_STRONG};
    border-radius: 10px;
    padding: 8px 16px;
    display: flex;
    align-items: center;
    gap: 14px;
    box-shadow: 0 4px 14px rgba(6, 78, 59, 0.08);
    font-size: 13px;
  }}
  .toolbar button {{
    background: {C_TEAL};
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
    cursor: pointer;
    font-family: inherit;
  }}
  .toolbar button.secondary {{
    background: {C_MINT_BG};
    color: {C_FOREST};
    border: 1px solid {C_BORDER_STRONG};
  }}
  .slide-wrap {{
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .slide-meta {{
    font-size: 12px;
    font-weight: 600;
    color: {C_TEXT_MUTED};
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0 4px;
  }}
  .trans-pill {{
    background: {C_TEAL_LIGHT};
    color: {C_FOREST};
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
  }}
  .slide {{
    position: relative;
    width: {slide_w_px}px;
    height: {slide_h_px}px;
    background: {C_WHITE};
    overflow: hidden;
    box-shadow: 0 12px 32px rgba(6, 78, 59, 0.14);
    border: 1px solid {C_BORDER};
  }}
  .el {{
    position: absolute;
  }}
  .anim-in {{
    animation-duration: 0.42s;
    animation-timing-function: cubic-bezier(0.22, 1, 0.36, 1);
    animation-fill-mode: both;
  }}
  body.no-anim .anim-in {{
    animation: none !important;
    opacity: 1 !important;
    transform: none !important;
    clip-path: none !important;
  }}
  body.solo-mode {{
    padding: 0;
    background: #FFFFFF;
    gap: 0;
  }}
  body.solo-mode .toolbar,
  body.solo-mode .slide-meta {{
    display: none !important;
  }}
  body.solo-mode .slide-wrap {{
    display: none;
  }}
  body.solo-mode .slide-wrap.active-solo {{
    display: block;
  }}
  body.solo-mode .slide {{
    box-shadow: none;
    border: none;
  }}
  @keyframes kFade {{
    from {{ opacity: 0; }}
    to {{ opacity: 1; }}
  }}
  @keyframes kFlyBottom {{
    from {{ opacity: 0; transform: translateY(18px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  @keyframes kFlyLeft {{
    from {{ opacity: 0; transform: translateX(-20px); }}
    to {{ opacity: 1; transform: translateX(0); }}
  }}
  @keyframes kFlyRight {{
    from {{ opacity: 0; transform: translateX(20px); }}
    to {{ opacity: 1; transform: translateX(0); }}
  }}
  @keyframes kZoom {{
    from {{ opacity: 0; transform: scale(0.92); }}
    to {{ opacity: 1; transform: scale(1); }}
  }}
  @keyframes kWipeLeft {{
    from {{ opacity: 0; clip-path: inset(0 100% 0 0); }}
    to {{ opacity: 1; clip-path: inset(0 0 0 0); }}
  }}
  .anim-fade-center {{ animation-name: kFade; }}
  .anim-fly-bottom {{ animation-name: kFlyBottom; }}
  .anim-fly-top {{ animation-name: kFlyBottom; }}
  .anim-fly-left {{ animation-name: kFlyLeft; }}
  .anim-fly-right {{ animation-name: kFlyRight; }}
  .anim-zoom-center {{ animation-name: kZoom; }}
  .anim-wipe-left {{ animation-name: kWipeLeft; }}
  .anim-wipe-right {{ animation-name: kWipeLeft; }}
  .anim-wipe-bottom {{ animation-name: kFlyBottom; }}
  @media print {{
    body {{ padding: 0; background: #FFFFFF; gap: 0; }}
    .toolbar, .slide-meta {{ display: none; }}
    .slide {{ box-shadow: none; border: none; page-break-after: always; }}
  }}
</style>
</head>
<body>
  <div class="toolbar">
    <strong>CCA 16:9 Slide Deck Preview (9 Slides)</strong>
    <button type="button" onclick="replayAnimations()">Replay Animations</button>
    <button type="button" class="secondary" onclick="window.print()">Print / Save PDF</button>
  </div>
  {"".join(slides_html)}
  <script>
    const params = new URLSearchParams(window.location.search);
    if (params.get('static') === '1') {{
      document.body.classList.add('no-anim');
    }}
    const soloSlide = params.get('slide');
    if (soloSlide) {{
      document.body.classList.add('solo-mode');
      const target = document.querySelector(`[data-slide-wrap="${{soloSlide}}"]`);
      if (target) target.classList.add('active-solo');
    }}
    function replayAnimations() {{
      document.querySelectorAll('.anim-in').forEach((el) => {{
        const name = getComputedStyle(el).animationName;
        el.style.animationName = 'none';
        void el.offsetWidth;
        el.style.animationName = '';
      }});
    }}
  </script>
</body>
</html>
"""
    out_path.write_text(doc, encoding="utf-8")


# ---------------------------------------------------------------------------
# Automated OOXML & Humanizer Verification
# ---------------------------------------------------------------------------


def validate_deck_and_humanizer(pptx_path: Path, html_path: Path) -> None:
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 9, f"Expected 9 slides, found {len(prs.slides)}"

    expected_order = ["cSld", "clrMapOvr", "transition", "timing"]
    all_texts: list[tuple[str, str]] = []

    for idx, slide in enumerate(prs.slides, start=1):
        sld_el = slide._element
        child_locals = [etree.QName(ch.tag).localname for ch in sld_el]
        filtered = [t for t in child_locals if t in expected_order]
        assert filtered == expected_order, f"Slide {idx} invalid <p:sld> order: {child_locals}"

        trans_el = sld_el.find(qn("p:transition"))
        timing_el = sld_el.find(qn("p:timing"))
        assert trans_el is not None, f"Slide {idx} missing <p:transition>"
        assert timing_el is not None, f"Slide {idx} missing <p:timing>"

        # Check spTgt/@spid integrity against actual slide shapes
        slide_spids = {shp.shape_id for shp in slide.shapes}
        sp_tgts = timing_el.findall(f".//{qn('p:spTgt')}")
        assert len(sp_tgts) > 0, f"Slide {idx} has zero animated spTgt targets"
        for tgt in sp_tgts:
            spid_val = int(tgt.get("spid"))
            assert spid_val in slide_spids, f"Slide {idx} references missing spid={spid_val}"

        # Check all cTn/@id values are unique positive integers
        ctns = timing_el.findall(f".//{qn('p:cTn')}")
        ctn_ids = [int(el.get("id")) for el in ctns]
        assert all(cid > 0 for cid in ctn_ids), f"Slide {idx} has non-positive cTn/@id"
        assert len(ctn_ids) == len(set(ctn_ids)), f"Slide {idx} has duplicate cTn/@id: {ctn_ids}"

        # Collect slide text and notes for humanizer + navy audit
        for shp in slide.shapes:
            if shp.has_text_frame:
                all_texts.append((f"Slide {idx} shape '{shp.name}'", shp.text_frame.text))
            if shp.has_table:
                for row in shp.table.rows:
                    for cell in row.cells:
                        all_texts.append((f"Slide {idx} table", cell.text))
        if slide.has_notes_slide:
            all_texts.append((f"Slide {idx} notes", slide.notes_slide.notes_text_frame.text))

    # Humanizer audit across all text frames & notes
    violations: list[str] = []
    for loc, txt in all_texts:
        if "\u2014" in txt or "\u2013" in txt:
            violations.append(f"{loc}: em/en dash found in {txt!r}")
        if "\u201c" in txt or "\u201d" in txt or "\u2018" in txt or "\u2019" in txt:
            violations.append(f"{loc}: curly quote found in {txt!r}")
        if " -- " in txt:
            violations.append(f"{loc}: spaced double hyphen found in {txt!r}")
        for m in BANNED_WORDS_PATTERN.finditer(txt):
            violations.append(f"{loc}: banned word '{m.group(0)}' in {txt!r}")
        for m in BANNED_PHRASES_PATTERN.finditer(txt):
            violations.append(f"{loc}: banned phrase '{m.group(0)}' in {txt!r}")

    assert not violations, "Humanizer audit failed:\n" + "\n".join(violations)

    # Color audit on HTML & script source (zero navy blues)
    html_src = html_path.read_text(encoding="utf-8")
    for hx in FORBIDDEN_HEXES:
        assert hx.lower() not in html_src.lower(), f"Forbidden navy hex #{hx} found in HTML preview"

    # Also check raw slide XML inside .pptx for forbidden navy hexes
    for idx, slide in enumerate(prs.slides, start=1):
        xml_str = etree.tostring(slide._element).decode("utf-8").lower()
        for hx in FORBIDDEN_HEXES:
            assert hx.lower() not in xml_str, f"Forbidden navy hex #{hx} found in Slide {idx} XML"


def main() -> None:
    db = DeckBuilder()
    build_slide_1(db)
    build_slide_2(db)
    build_slide_3(db)
    build_slide_4(db)
    build_slide_5(db)
    build_slide_6(db)
    build_slide_7(db)
    build_slide_8(db)
    build_slide_9(db)

    db.inject_ooxml_transitions_and_animations()
    PPTX_PATH.parent.mkdir(parents=True, exist_ok=True)
    db.prs.save(str(PPTX_PATH))
    write_html_preview(db.records, HTML_PATH)
    validate_deck_and_humanizer(PPTX_PATH, HTML_PATH)
    print(f"OK: Saved {PPTX_PATH} ({PPTX_PATH.stat().st_size} bytes) and {HTML_PATH} ({HTML_PATH.stat().st_size} bytes)")
    print("OK: Verified 9 slides, ECMA-376 <p:sld> child order, spid/cTn integrity, 0 em/en dashes, 0 banned AI words, 0 navy colors.")


if __name__ == "__main__":
    main()
