#!/usr/bin/env python3
"""Generate and audit the v1.2 T6 Editorial Oral editable PPTX template demo."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import pptx_toolkit as tk


def _wave(slide, x, y, w, h, ys, color="#2D74B3", pt=1.5):
    pts = [(x + i * w / (len(ys) - 1), y + (1 - v) * h) for i, v in enumerate(ys)]
    return tk.add_arrow(slide, pts, color, pt, head_end=False)


def _mini_curve_box(slide, x, y, w, h, curves, title_runs, masked=False):
    tk.add_rounded_box(slide, x, y, w, h, "#FFFFFF", tk.T6_PALETTE["ink"], 1.15, radius=0.08)
    tk.add_rich_text(slide, title_runs, x=x + 0.04, y=y + 0.03, w=w - 0.08, h=0.22,
                     align="left", valign="top", margin_in=0.01)
    px, py, pw, ph = x + 0.08, y + 0.28, w - 0.16, h - 0.36
    tk.add_rounded_box(slide, px, py, pw, ph, "#FAFBFC", "#C9D1DA", 0.6, radius=0.04)
    for ys, col in curves:
        _wave(slide, px + 0.03, py + 0.04, pw - 0.06, ph - 0.08, ys, col, 1.35)
    if masked:
        mx, mw = px + pw * 0.46, pw * 0.52
        tk.add_rounded_box(slide, mx, py + 0.02, mw, ph - 0.04, "#EAECEF", "#8A939E", 0.7,
                           dash="dash", radius=0.03)
        tk.add_lock_icon(slide, mx + mw / 2, py + ph / 2, height=0.23)


def _legend_box(slide, x, y, w, h):
    tk.add_rounded_box(slide, x, y, w, h, "#FFFFFF", tk.T6_PALETTE["ink"], 1.25, radius=0.06)
    tk.add_rich_text(slide, [dict(text="Legend", bold=True, size_pt=12)],
                     x=x, y=y + 0.05, w=w, h=0.26, align="center", margin_in=0.01)
    col1, col2 = x + 0.24, x + w * 0.54
    y0, dy = y + 0.43, 0.25
    tk.add_flame_icon(slide, col1, y0, 0.20)
    tk.add_snowflake_icon(slide, col1, y0 + dy, 0.09)
    tk.add_lock_icon(slide, col1, y0 + 2 * dy, 0.18)
    tk.add_zero_init_badge(slide, col1, y0 + 3 * dy, 0.17)
    tk.add_stop_grad_badge(slide, col1, y0 + 4 * dy, 0.24, 0.16)
    for i, label in enumerate(("Trainable", "Frozen", "Causal Mask", "Zero-Init", "Stop-Grad")):
        tk.add_rich_text(slide, [dict(text=label, size_pt=9.2)],
                         x=col1 + 0.16, y=y0 + i * dy - 0.10, w=1.05, h=0.20,
                         align="left", margin_in=0.01)
    tk.add_vector_op_circle(slide, col2, y0, 0.17, "add")
    tk.add_vector_op_circle(slide, col2, y0 + dy, 0.17, "mul")
    for i, sym in enumerate(("σ", "G", "C"), start=2):
        tk.add_badge_circle(slide, col2, y0 + i * dy, 0.17, sym, "#F8F9FA",
                            tk.T6_PALETTE["ink"], size_pt=8.5)
    for i, label in enumerate(("Add", "Mul", "Sigmoid", "Conv", "Concat")):
        tk.add_rich_text(slide, [dict(text=label, size_pt=9.2)],
                         x=col2 + 0.15, y=y0 + i * dy - 0.10, w=0.95, h=0.20,
                         align="left", margin_in=0.01)
    # Token pastel swatches row
    sw_x = x + 0.18
    for idx, col in enumerate(tk.T6_PALETTE["matrix_pastel"]):
        tk.add_rounded_box(slide, sw_x + idx * 0.17, y + h - 0.27, 0.15, 0.15,
                           col, tk.T6_PALETTE["ink"], 0.6, radius=0.08)
    tk.add_rich_text(slide, [dict(text="Token / Reliability", size_pt=8.8, bold=True)],
                     x=sw_x + 0.94, y=y + h - 0.29, w=w - 1.25, h=0.19,
                     align="left", margin_in=0.01)


def build_demo(out_path: Path) -> Path:
    P = tk.T6_PALETTE
    deck, slide = tk.create_canvas(13.333333, 8.000)

    # === Top open-canvas inputs ===
    _mini_curve_box(slide, 0.30, 0.42, 1.52, 1.05,
                    [([0.25, 0.55, 0.35, 0.72, 0.48, 0.65, 0.42], "#2D74B3"),
                     ([0.12, 0.30, 0.22, 0.48, 0.32, 0.42, 0.28], "#78A9D6")],
                    [dict(text="Input X", bold=True, size_pt=10.5),
                     dict(text=" (L × S)", size_pt=9.2, italic=True)])
    _mini_curve_box(slide, 0.30, 1.72, 1.52, 1.05,
                    [([0.22, 0.60, 0.45, 0.28, 0.66, 0.52, 0.36], "#2E9A84"),
                     ([0.45, 0.26, 0.55, 0.42, 0.22, 0.46, 0.58], "#E07A4B")],
                    [dict(text="Input E", bold=True, size_pt=10.5),
                     dict(text=" (L × C)", size_pt=9.2, italic=True)])
    _mini_curve_box(slide, 0.30, 3.30, 1.52, 1.05,
                    [([0.35, 0.62, 0.28, 0.54, 0.40], "#E07A4B")],
                    [dict(text="Future E", bold=True, size_pt=10.5),
                     dict(text="fut", sub=True, size_pt=8.5, italic=True)],
                    masked=True)

    # Vertical preprocessing pill
    tk.add_vertical_pill(slide, 2.02, 0.46, 0.34, 2.34, "Norm + Patch",
                         P["gray_pill"], P["ink"], 1.2, size_pt=10)
    tk.add_arrow(slide, [(1.82, 0.94), (2.02, 0.94)], P["ink"], 1.25)
    tk.add_arrow(slide, [(1.82, 2.24), (2.02, 2.24)], P["ink"], 1.25)

    # Tapering trapezoid encoders
    enc_a = tk.add_trapezoid(slide, 2.60, 0.50, 1.08, 0.92, P["lavender"], P["ink"], 1.3)
    tk.add_rich_text(enc_a, [dict(text="Encoder A", bold=True, size_pt=10.5)], margin_in=0.04)
    tk.add_flame_icon(slide, 3.14, 0.69, 0.19)
    enc_b = tk.add_trapezoid(slide, 2.60, 1.78, 1.08, 0.92, P["apricot"], P["ink"], 1.3)
    tk.add_rich_text(enc_b, [dict(text="Encoder B", bold=True, size_pt=10.5)], margin_in=0.04)
    tk.add_snowflake_icon(slide, 3.14, 1.98, 0.09)
    tk.add_arrow(slide, [(2.36, 0.96), (2.60, 0.96)], P["ink"], 1.25)
    tk.add_arrow(slide, [(2.36, 2.24), (2.60, 2.24)], P["ink"], 1.25)

    # 2.5D tensor slabs + 5x5 pastel reliability matrix
    tk.add_isometric_slabs(slide, 3.92, 0.68, 0.56, 0.56, count=3, fill_hex=P["lavender"],
                           side_hex="#C6B2E6", top_hex=P["lavender_soft"], gap=0.10)
    tk.add_rich_text(slide, [dict(text="H", italic=True, bold=True, size_pt=10.5),
                             dict(text="a", sub=True, italic=True, size_pt=8.5),
                             dict(text=", H", italic=True, bold=True, size_pt=10.5),
                             dict(text="b", sub=True, italic=True, size_pt=8.5)],
                     x=3.85, y=0.39, w=0.95, h=0.25, margin_in=0)
    tk.add_pastel_matrix(slide, 3.94, 1.88, rows=5, cols=5, cell_size=0.15)
    tk.add_rich_text(slide, [dict(text="M (R / Gate)", italic=True, size_pt=9.5, bold=True)],
                     x=3.80, y=1.60, w=1.06, h=0.24, margin_in=0)
    tk.add_arrow(slide, [(3.68, 0.96), (3.92, 0.96)], P["ink"], 1.25)
    tk.add_arrow(slide, [(3.68, 2.24), (3.94, 2.24)], P["ink"], 1.25)

    # Core Module A (upper aqua block)
    mod_a = tk.add_rounded_box(slide, 5.04, 0.44, 1.12, 1.00, P["aqua"], P["ink"], 1.4, radius=0.18)
    tk.add_rich_text(mod_a, [dict(text="Module A", bold=True, size_pt=11.5)],
                     valign="top", margin_in=0.12)
    tk.add_flame_icon(slide, 5.36, 1.12, 0.22)
    tk.add_zero_init_badge(slide, 5.82, 1.12, 0.22)
    tk.add_arrow(slide, [(4.76, 0.96), (5.04, 0.96)], P["ink"], 1.25)

    # Updated slabs + Readout trapezoid + Denorm pill + Branch A output
    tk.add_isometric_slabs(slide, 6.42, 0.68, 0.56, 0.56, count=3, fill_hex="#A8DFD6",
                           side_hex="#84C6BC", top_hex="#D3F2EC", gap=0.10)
    tk.add_arrow(slide, [(6.16, 0.96), (6.42, 0.96)], P["ink"], 1.25)
    dec_a = tk.add_trapezoid(slide, 7.26, 0.50, 0.96, 0.92, P["mint"], P["ink"], 1.3)
    tk.add_rich_text(dec_a, [dict(text="Readout", bold=True, size_pt=10.5)], margin_in=0.04)
    tk.add_arrow(slide, [(7.18, 0.96), (7.26, 0.96)], P["ink"], 1.25)
    tk.add_vertical_pill(slide, 8.40, 0.52, 0.30, 0.88, "Denorm", P["gray_pill"], P["ink"], 1.1, 9)
    tk.add_arrow(slide, [(8.22, 0.96), (8.40, 0.96)], P["ink"], 1.25)
    _mini_curve_box(slide, 8.88, 0.44, 1.38, 1.00,
                    [([0.22, 0.62, 0.44, 0.78, 0.58, 0.72, 0.46], "#2D74B3")],
                    [dict(text="Ŷ", italic=True, bold=True, size_pt=10.5),
                     dict(text="(a)", sup=True, italic=True, size_pt=8.5),
                     dict(text=" (H × S)", italic=True, size_pt=8.8)])
    tk.add_arrow(slide, [(8.70, 0.96), (8.88, 0.96)], P["ink"], 1.25)

    # Hero vertical coral pill: Module B
    mod_b = tk.add_rounded_box(slide, 5.18, 1.88, 0.84, 2.38, P["coral_hero"], P["ink"], 1.5, radius=0.22)
    tk.add_flame_icon(slide, 5.60, 2.34, 0.24)
    tk.add_rich_text(mod_b, [dict(text="Module B", bold=True, size_pt=11.5)], margin_in=0.03)
    tk.add_zero_init_badge(slide, 5.60, 3.74, 0.24)
    tk.add_arrow(slide, [(4.69, 2.26), (5.18, 2.26)], P["ink"], 1.25)
    tk.add_arrow(slide, [(1.82, 3.84), (5.18, 3.84)], P["ink"], 1.25)
    tk.add_rich_text(slide, [dict(text="E", italic=True, bold=True, size_pt=9.5),
                             dict(text="fut", sub=True, italic=True, size_pt=8),
                             dict(text=", μ, σ", italic=True, size_pt=9.2)],
                     x=2.70, y=3.56, w=1.45, h=0.24, margin_in=0)

    # Optional stop-grad surrogate arrow from Readout to Module B
    tk.add_arrow(slide, [(7.56, 1.38), (7.56, 1.62), (5.60, 1.62), (5.60, 1.88)],
                 P["aqua_border"], 1.25, dash="dash")
    tk.add_stop_grad_badge(slide, 6.45, 1.62, 0.26, 0.18)

    # Repaired slab + Branch B output
    tk.add_isometric_slabs(slide, 6.32, 2.02, 0.66, 0.36, count=2, fill_hex=P["apricot"],
                           side_hex="#E5B289", top_hex="#FEE8D5", gap=0.14)
    tk.add_arrow(slide, [(6.02, 2.20), (6.32, 2.20)], P["ink"], 1.25)
    _mini_curve_box(slide, 8.20, 3.46, 1.38, 1.00,
                    [([0.30, 0.68, 0.42, 0.56, 0.72, 0.46, 0.60], "#E07A4B"),
                     ([0.24, 0.48, 0.60, 0.38, 0.52, 0.66, 0.40], "#2E9A84")],
                    [dict(text="Ŷ", italic=True, bold=True, size_pt=10.5),
                     dict(text="(b)", sup=True, italic=True, size_pt=8.5),
                     dict(text=" (H × S)", italic=True, size_pt=8.8)])
    tk.add_arrow(slide, [(6.02, 3.96), (8.20, 3.96)], P["ink"], 1.25)

    # Center dashed Train-Only Supervision box
    tk.add_rounded_box(slide, 7.36, 1.82, 2.52, 1.46, "#FFFFFF", P["ink"], 1.25,
                       dash="dash", radius=0.10)
    tk.add_rich_text(slide, [dict(text="Train-Only Supervision", bold=True, size_pt=10.8)],
                     x=7.42, y=1.88, w=2.40, h=0.25, margin_in=0.01)
    for i, bh in enumerate((0.20, 0.36, 0.28, 0.40, 0.16, 0.25)):
        tk.add_rounded_box(slide, 7.56 + i * 0.14, 2.68 - bh, 0.10, bh,
                           P["matrix_pastel"][i % 4], P["ink"], 0.5, radius=0.08)
    for i, col in enumerate(P["matrix_pastel"][:4]):
        tk.add_rounded_box(slide, 8.66 + i * 0.25, 2.38, 0.25, 0.22, col, P["ink"], 0.6, radius=0.04)
    loss_pill = tk.add_rounded_box(slide, 7.54, 2.82, 2.16, 0.34, P["mint_pill"],
                                   P["mint_border"], 1.0, radius=0.22)
    tk.add_rich_text(loss_pill, [dict(text="L", italic=True, bold=True, size_pt=10),
                                 dict(text="spec", sub=True, italic=True, size_pt=8),
                                 dict(text=" + L", italic=True, bold=True, size_pt=10),
                                 dict(text="aux", sub=True, italic=True, size_pt=8),
                                 dict(text=" + L", italic=True, bold=True, size_pt=10),
                                 dict(text="reg", sub=True, italic=True, size_pt=8)], margin_in=0.01)
    tk.add_arrow(slide, [(7.12, 2.20), (7.36, 2.20)], P["ink"], 1.1)
    tk.add_arrow(slide, [(7.92, 1.82), (7.92, 1.32)], P["loss_red"], 1.15, dash="dash")
    tk.add_arrow(slide, [(7.36, 2.98), (6.02, 2.98)], P["loss_red"], 1.15, dash="dash")
    tk.add_arrow(slide, [(9.88, 2.80), (10.36, 2.80)], P["loss_red"], 1.15, dash="dash")

    # Top-right Legend box
    _legend_box(slide, 10.56, 0.28, 2.48, 2.04)

    # Right Fusion Head + Final Forecast
    fuse = tk.add_rounded_box(slide, 10.36, 2.48, 0.72, 1.86, P["periwinkle"], P["ink"], 1.4, radius=0.22)
    tk.add_flame_icon(slide, 10.72, 2.82, 0.21)
    tk.add_rich_text(fuse, [dict(text="Fusion\nHead", bold=True, size_pt=10.5)], margin_in=0.02)
    tk.add_zero_init_badge(slide, 10.72, 3.98, 0.21)
    tk.add_arrow(slide, [(10.26, 0.96), (10.38, 0.96), (10.38, 2.38), (10.72, 2.38), (10.72, 2.48)], P["ink"], 1.25)
    tk.add_arrow(slide, [(9.58, 3.96), (10.36, 3.96)], P["ink"], 1.25)

    _mini_curve_box(slide, 11.40, 2.86, 1.62, 1.12,
                    [([0.28, 0.56, 0.36, 0.74, 0.52, 0.70, 0.60], "#2D74B3"),
                     ([0.16, 0.42, 0.24, 0.60, 0.40, 0.56, 0.46], "#9EC4EA")],
                    [dict(text="Output Ŷ", bold=True, size_pt=10.5),
                     dict(text=" (H × S)", italic=True, size_pt=8.8)])
    tk.add_arrow(slide, [(11.08, 3.42), (11.40, 3.42)], P["ink"], 1.35)

    # === Bottom Triple Dashed Zoom-in Callouts ===
    panels = [
        (0.30, 4.10, P["aqua_zone"], P["aqua_border"], "Module A (Cross-Interaction)"),
        (4.62, 4.10, P["peach_zone"], P["coral_border"], "Module B (Gated Bridge)"),
        (8.94, 4.08, P["periwinkle_zone"], P["periwinkle_border"], "Fusion Head (Adaptive Blend)"),
    ]
    for px, pw, fill, border, title in panels:
        tk.add_rounded_box(slide, px, 5.26, pw, 2.42, fill, border, 1.35, dash="dash", radius=0.06)
        tk.add_rich_text(slide, [dict(text=title, bold=True, size_pt=11.5)],
                         x=px + 0.10, y=5.36, w=pw - 0.20, h=0.28, margin_in=0.01)
        tk.add_arrow(slide, [(px + 0.20, 5.68), (px + pw - 0.20, 5.68)], border, 0.85, head_end=False)

    # Dashed leader arrows from bottom panels up to hero blocks
    tk.add_arrow(slide, [(4.30, 5.26), (4.30, 4.86), (4.94, 4.86), (4.94, 1.26), (5.04, 1.26)],
                 P["aqua_border"], 1.15, dash="dash")
    tk.add_arrow(slide, [(6.67, 5.26), (6.67, 4.86), (5.60, 4.86), (5.60, 4.26)],
                 P["coral_border"], 1.15, dash="dash")
    tk.add_arrow(slide, [(10.72, 5.26), (10.72, 4.34)], P["periwinkle_border"], 1.15, dash="dash")

    # Panel A internals
    tk.add_isometric_slabs(slide, 0.56, 6.18, 0.44, 0.44, count=2, fill_hex=P["lavender"], gap=0.08)
    gbox = tk.add_rounded_box(slide, 1.24, 6.08, 0.58, 0.72, P["aqua"], P["ink"], 1.0, radius=0.14)
    tk.add_rich_text(gbox, [dict(text="Gate", bold=True, size_pt=9.5)], valign="top", margin_in=0.08)
    tk.add_badge_circle(slide, 1.53, 6.56, 0.20, "σ", "#FFFFFF", P["ink"], size_pt=9)
    ca = tk.add_rounded_box(slide, 2.06, 5.96, 1.02, 0.96, P["periwinkle"], P["ink"], 1.0, radius=0.12)
    tk.add_rich_text(ca, [dict(text="Cross-Attn", bold=True, size_pt=9)], valign="top", margin_in=0.06)
    tk.add_pastel_matrix(slide, 2.31, 6.26, rows=4, cols=4, cell_size=0.13)
    tk.add_zero_init_badge(slide, 3.38, 6.18, 0.20)
    tk.add_vector_op_circle(slide, 3.38, 6.50, 0.22, "add")
    tk.add_isometric_slabs(slide, 3.66, 6.20, 0.42, 0.46, count=2, fill_hex="#A8DFD6", gap=0.08)
    tk.add_arrow(slide, [(1.08, 6.44), (1.24, 6.44)], P["ink"], 1.0)
    tk.add_arrow(slide, [(1.82, 6.44), (2.06, 6.44)], P["ink"], 1.0)
    tk.add_arrow(slide, [(3.08, 6.50), (3.27, 6.50)], P["ink"], 1.0)
    tk.add_arrow(slide, [(3.49, 6.50), (3.66, 6.50)], P["ink"], 1.0)
    tk.add_arrow(slide, [(0.78, 6.72), (0.78, 7.12), (3.38, 7.12), (3.38, 6.61)], P["ink"], 1.0)

    # Panel B internals
    tk.add_pastel_matrix(slide, 4.92, 6.06, rows=5, cols=5, cell_size=0.14)
    tk.add_badge_circle(slide, 6.04, 6.04, 0.24, "Δ²", "#FFFFFF", P["ink"], size_pt=8.5)
    tk.add_rounded_box(slide, 5.84, 6.24, 0.42, 0.42, "#FFF4D9", P["ink"], 0.9, radius=0.12)
    tk.add_arrow(slide, [(5.89, 6.58), (6.00, 6.58), (6.16, 6.32), (6.21, 6.32)], "#E07A4B", 1.35, head_end=False)
    tk.add_pastel_matrix(slide, 6.52, 6.10, rows=4, cols=4, cell_size=0.15, mask_diag=True)
    tk.add_rich_text(slide, [dict(text="Masked Attn", bold=True, size_pt=8.5)],
                     x=6.42, y=5.82, w=0.84, h=0.22, margin_in=0)
    tk.add_zero_init_badge(slide, 7.46, 6.22, 0.20)
    tk.add_isometric_slabs(slide, 7.78, 6.16, 0.56, 0.46, count=1, fill_hex=P["apricot"])
    tk.add_arrow(slide, [(5.62, 6.44), (5.84, 6.44)], P["ink"], 1.0)
    tk.add_arrow(slide, [(6.26, 6.44), (6.52, 6.44)], P["ink"], 1.0)
    tk.add_arrow(slide, [(7.12, 6.44), (7.78, 6.44)], P["ink"], 1.0)

    # Panel C internals
    tk.add_rich_text(slide, [dict(text="Ŷ(a)", italic=True, bold=True, size_pt=9.5)],
                     x=9.12, y=6.04, w=0.48, h=0.22, margin_in=0)
    tk.add_rich_text(slide, [dict(text="Ŷ(b)", italic=True, bold=True, size_pt=9.5)],
                     x=9.12, y=6.62, w=0.48, h=0.22, margin_in=0)
    mlp = tk.add_trapezoid(slide, 9.82, 6.00, 0.72, 0.88, P["lavender"], P["ink"], 1.1)
    tk.add_rich_text(mlp, [dict(text="MLP", bold=True, size_pt=9.5)], margin_in=0.02)
    act = tk.add_rounded_box(slide, 10.76, 6.26, 0.54, 0.36, P["lavender_soft"], P["ink"], 1.0, radius=0.20)
    tk.add_rich_text(act, [dict(text="tanh", italic=True, bold=True, size_pt=9)], margin_in=0.02)
    tk.add_zero_init_badge(slide, 11.58, 6.44, 0.22)
    tk.add_vector_op_circle(slide, 12.06, 6.44, 0.24, "add")
    tk.add_rich_text(slide, [dict(text="Ŷ", italic=True, bold=True, size_pt=13)],
                     x=12.42, y=6.30, w=0.38, h=0.28, margin_in=0)
    tk.add_arrow(slide, [(9.58, 6.16), (9.82, 6.16)], P["ink"], 1.0)
    tk.add_arrow(slide, [(9.58, 6.72), (9.82, 6.72)], P["ink"], 1.0)
    tk.add_arrow(slide, [(10.54, 6.44), (10.76, 6.44)], P["ink"], 1.0)
    tk.add_arrow(slide, [(11.30, 6.44), (11.47, 6.44)], P["ink"], 1.0)
    tk.add_arrow(slide, [(11.69, 6.44), (11.94, 6.44)], P["ink"], 1.0)
    tk.add_arrow(slide, [(12.18, 6.44), (12.42, 6.44)], P["ink"], 1.0)

    # Equation slot tags
    for px, pw, tag in ((0.30, 4.10, "Eq. (1)–(2)"), (4.62, 4.10, "Eq. (3)–(4)"), (8.94, 4.08, "Eq. (5)")):
        tk.add_rich_text(slide, [dict(text=tag, italic=True, size_pt=9.5)],
                         x=px + pw - 1.05, y=7.34, w=0.92, h=0.24, align="right", margin_in=0)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    deck.save(out_path)
    report = tk.audit(out_path)
    if not report["ok"] or report["warnings"]:
        raise RuntimeError("T6 demo audit failed: " + " | ".join(report["errors"] + report["warnings"]))
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(SCRIPT_DIR.parent / "tmp" / "t6_demo_template.pptx"))
    args = parser.parse_args()
    saved = build_demo(Path(args.out))
    print(f"Saved: {saved}")
