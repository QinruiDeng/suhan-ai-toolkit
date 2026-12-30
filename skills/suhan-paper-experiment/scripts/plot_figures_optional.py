#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Optional matplotlib figure renderer for suhan-paper-experiment (v1.0).

Strictly optional: imports matplotlib lazily inside render_figures(). If matplotlib is not
installed, exits 0 with structured JSON (`skipped: true`) instead of crashing.
When matplotlib is present, forces Times New Roman / STIX + pdf.fonttype=42 so 0 Computer
Modern fonts leak into compiled LaTeX PDFs.
Exit codes: 0 = rendered or gracefully skipped, 1 = missing CSV / render error, 2 = invalid input.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import re
import sys
from typing import Any


class InputError(ValueError):
    """Invalid CLI arguments or blueprint schema (exit 2)."""


def dump_json(obj: Any, indent: int | None = 2) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=indent, allow_nan=False)


def _read_csv_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _to_float(val: Any) -> float | None:
    try:
        x = float(val)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def compute_pareto_frontier(
    points: list[tuple[float, float, str]],
    x_direction: str = "lower",
    y_direction: str = "higher",
) -> list[tuple[float, float, str]]:
    """Return non-dominated empirical Pareto points sorted by x ascending."""
    non_dom: list[tuple[float, float, str]] = []
    for idx, (x_i, y_i, lbl_i) in enumerate(points):
        dominated = False
        for jdx, (x_j, y_j, _) in enumerate(points):
            if idx == jdx:
                continue
            x_better_eq = (x_j <= x_i) if x_direction == "lower" else (x_j >= x_i)
            y_better_eq = (y_j >= y_i) if y_direction == "higher" else (y_j <= y_i)
            x_strict = (x_j < x_i) if x_direction == "lower" else (x_j > x_i)
            y_strict = (y_j > y_i) if y_direction == "higher" else (y_j < y_i)
            if x_better_eq and y_better_eq and (x_strict or y_strict):
                dominated = True
                break
        if not dominated:
            non_dom.append((x_i, y_i, lbl_i))
    non_dom.sort(key=lambda pt: pt[0])
    return non_dom


def _configure_tnr_stix_rcparams(matplotlib_mod: Any) -> None:
    """Enforce zero Computer Modern font leakage in PDF/PS/PNG outputs."""
    matplotlib_mod.rcParams.update({
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Times", "STIXGeneral", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "axes.unicode_minus": False,
        "axes.edgecolor": "#333333",
        "axes.linewidth": 0.8,
        "grid.alpha": 0.3,
        "grid.linestyle": "--",
    })


def render_figures(
    blueprints_path: Path,
    out_dir: Path,
    formats: tuple[str, ...] = ("pdf", "png"),
) -> dict[str, Any]:
    if not blueprints_path.is_file():
        raise InputError(f"figure_blueprints.json not found: {blueprints_path}")
    try:
        payload = json.loads(blueprints_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"Invalid figure_blueprints JSON: {exc}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("figures"), list):
        raise InputError("figure_blueprints.json must be an object containing a 'figures' list")

    # Lazy optional import
    try:
        import matplotlib  # type: ignore
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # type: ignore
    except ImportError:
        return {
            "schema_version": "1.0",
            "ok": True,
            "skipped": True,
            "reason": "matplotlib is not installed; optional plotting skipped cleanly",
            "rendered": [],
            "errors": [],
            "warnings": ["matplotlib unavailable; install matplotlib to render optional charts"],
        }

    _configure_tnr_stix_rcparams(matplotlib)
    out_dir.mkdir(parents=True, exist_ok=True)
    bp_root = blueprints_path.parent

    rendered: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []
    palette = ["#2B5C8F", "#D96B43", "#4F8A6E", "#8B6BB1", "#C49A3B", "#5B8DB8"]

    for idx, spec in enumerate(payload["figures"]):
        if not isinstance(spec, dict):
            errors.append(f"figures[{idx}] is not a JSON object")
            continue
        fid = str(spec.get("figure_id") or f"fig_{idx + 1}")
        slug = re.sub(r"[^A-Za-z0-9]+", "_", fid.replace("fig:", "")).strip("_") or f"fig_{idx + 1}"
        if spec.get("status") in ("missing", "needs_data"):
            warnings.append(f"{fid}: skipped (status={spec.get('status')})")
            continue

        raw_csv = spec.get("csv_path")
        if not isinstance(raw_csv, str) or not raw_csv.strip():
            errors.append(f"{fid}: missing csv_path")
            continue
        csv_path = Path(raw_csv)
        if not csv_path.is_absolute():
            csv_path = (bp_root / csv_path).resolve()
        if not csv_path.is_file():
            errors.append(f"{fid}: CSV file not found: {csv_path}")
            continue

        rows = _read_csv_rows(csv_path)
        if not rows:
            errors.append(f"{fid}: CSV has zero data rows: {csv_path}")
            continue

        ctype = str(spec.get("chart_type") or "bar").lower()
        x_col = str(spec.get("x_col") or "")
        y_col = str(spec.get("y_col") or "")
        x_label = str(spec.get("x_label") or x_col)
        y_label = str(spec.get("y_label") or y_col)
        title = str(spec.get("title") or "")

        fig, ax = plt.subplots(figsize=(5.6, 3.4), dpi=300)
        try:
            if ctype in ("bar", "ablation_breakdown"):
                labels = [str(r.get(x_col, "")) for r in rows]
                vals = [_to_float(r.get(y_col)) for r in rows]
                if any(v is None for v in vals):
                    errors.append(f"{fid}: non-numeric y_col '{y_col}' in {csv_path.name}")
                    continue
                yerr_col = spec.get("yerr_col")
                yerr = None
                if isinstance(yerr_col, str) and yerr_col in rows[0]:
                    parsed_err = [_to_float(r.get(yerr_col)) for r in rows]
                    if all(e is not None for e in parsed_err):
                        yerr = parsed_err
                positions = list(range(len(labels)))
                colors = [palette[0]] * max(0, len(labels) - 1) + [palette[1]] if labels else []
                bars = ax.bar(positions, vals, yerr=yerr, capsize=3, color=colors, edgecolor="#222222", linewidth=0.6)
                ax.set_xticks(positions)
                ax.set_xticklabels(labels, rotation=15 if len(labels) > 4 else 0, ha="right" if len(labels) > 4 else "center")
                for bar, v in zip(bars, vals):
                    ax.text(
                        bar.get_x() + bar.get_width() / 2.0,
                        v,
                        f"{v:.2f}",
                        ha="center",
                        va="bottom",
                        fontsize=8,
                    )
                ax.grid(axis="y")

            elif ctype in ("line", "convergence", "scaling_or_convergence", "sensitivity_curve"):
                group_col = spec.get("group_col")
                std_col = spec.get("std_col")
                groups: dict[str, list[dict[str, str]]] = {}
                if isinstance(group_col, str) and group_col in rows[0]:
                    for r in rows:
                        groups.setdefault(str(r.get(group_col, "")), []).append(r)
                else:
                    groups[y_label] = rows
                for g_idx, (gname, grows) in enumerate(groups.items()):
                    xs = [_to_float(r.get(x_col)) for r in grows]
                    ys = [_to_float(r.get(y_col)) for r in grows]
                    if any(x is None for x in xs) or any(y is None for y in ys):
                        errors.append(f"{fid}: non-numeric line data in {csv_path.name}")
                        break
                    color = palette[g_idx % len(palette)]
                    ax.plot(xs, ys, marker="o", linewidth=1.6, markersize=4, color=color, label=gname)
                    if isinstance(std_col, str) and std_col in grows[0]:
                        stds = [_to_float(r.get(std_col)) for r in grows]
                        if all(s is not None for s in stds):
                            lo = [y - s for y, s in zip(ys, stds)]
                            hi = [y + s for y, s in zip(ys, stds)]
                            ax.fill_between(xs, lo, hi, color=color, alpha=0.18)
                if len(groups) > 1:
                    ax.legend(frameon=False, fontsize=8)
                ax.grid(True)

            elif ctype in ("pareto", "pareto_efficiency", "pareto_scatter", "scatter"):
                label_col = str(spec.get("label_col") or "")
                pts: list[tuple[float, float, str]] = []
                for r in rows:
                    xv = _to_float(r.get(x_col))
                    yv = _to_float(r.get(y_col))
                    if xv is not None and yv is not None:
                        pts.append((xv, yv, str(r.get(label_col, ""))))
                if not pts:
                    errors.append(f"{fid}: no valid numeric Pareto points in {csv_path.name}")
                    continue
                ax.scatter([p[0] for p in pts], [p[1] for p in pts], color=palette[0], s=36, zorder=3)
                for xv, yv, lbl in pts:
                    if lbl:
                        ax.annotate(lbl, (xv, yv), textcoords="offset points", xytext=(4, 4), fontsize=8)
                frontier = compute_pareto_frontier(
                    pts,
                    x_direction=str(spec.get("x_direction") or "lower"),
                    y_direction=str(spec.get("y_direction") or "higher"),
                )
                if len(frontier) >= 2:
                    ax.plot(
                        [p[0] for p in frontier],
                        [p[1] for p in frontier],
                        linestyle="--",
                        linewidth=1.3,
                        color=palette[1],
                        label="Empirical Pareto frontier",
                        zorder=2,
                    )
                    ax.legend(frameon=False, fontsize=8)
                ax.grid(True)

            elif ctype in ("heatmap", "interaction_heatmap"):
                row_col = str(spec.get("row_col") or x_col)
                col_col = str(spec.get("col_col") or "")
                val_col = str(spec.get("val_col") or y_col)
                row_keys = list(dict.fromkeys(str(r.get(row_col, "")) for r in rows))
                col_keys = list(dict.fromkeys(str(r.get(col_col, "")) for r in rows))
                grid = [[float("nan") for _ in col_keys] for _ in row_keys]
                for r in rows:
                    rk = str(r.get(row_col, ""))
                    ck = str(r.get(col_col, ""))
                    vv = _to_float(r.get(val_col))
                    if rk in row_keys and ck in col_keys and vv is not None:
                        grid[row_keys.index(rk)][col_keys.index(ck)] = vv
                im = ax.imshow(grid, cmap="Blues", aspect="auto")
                ax.set_xticks(range(len(col_keys)))
                ax.set_xticklabels(col_keys)
                ax.set_yticks(range(len(row_keys)))
                ax.set_yticklabels(row_keys)
                for ri in range(len(row_keys)):
                    for ci in range(len(col_keys)):
                        if math.isfinite(grid[ri][ci]):
                            ax.text(ci, ri, f"{grid[ri][ci]:.2f}", ha="center", va="center", fontsize=8)
                fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
            else:
                errors.append(f"{fid}: unsupported chart_type '{ctype}'")
                continue

            ax.set_xlabel(x_label)
            ax.set_ylabel(y_label)
            if title and "?" not in title and "？" not in title:
                ax.set_title(title, fontsize=10)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

            outputs: list[str] = []
            for fmt in formats:
                dest = out_dir / f"fig_{slug}.{fmt}"
                fig.savefig(dest, bbox_inches="tight", dpi=300, facecolor="white")
                outputs.append(str(dest))
            rendered.append({"figure_id": fid, "chart_type": ctype, "outputs": outputs})
        finally:
            plt.close(fig)

    return {
        "schema_version": "1.0",
        "ok": len(errors) == 0,
        "skipped": False,
        "font_policy": {"pdf.fonttype": 42, "font.family": "serif", "mathtext.fontset": "stix"},
        "rendered": rendered,
        "errors": errors,
        "warnings": warnings,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Optional matplotlib renderer with strict Times New Roman / STIX zero-CM-font policy."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_render = sub.add_parser("render", help="Render figures from figure_blueprints.json")
    p_render.add_argument("--blueprints", type=Path, required=True, help="Path to figure_blueprints.json")
    p_render.add_argument("--out-dir", type=Path, required=True, help="Output directory for PDF/PNG charts")
    p_render.add_argument("--formats", default="pdf,png", help="Comma-separated formats (e.g. pdf,png,svg)")
    p_render.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        fmts = tuple(f.strip().lower() for f in args.formats.split(",") if f.strip())
        if not fmts or any(f not in ("pdf", "png", "svg") for f in fmts):
            raise InputError(f"Invalid --formats '{args.formats}' (allowed: pdf,png,svg)")
        res = render_figures(
            args.blueprints.expanduser().resolve(),
            args.out_dir.expanduser().resolve(),
            formats=fmts,
        )
        if args.json:
            print(dump_json(res, indent=2))
        else:
            state = "SKIPPED" if res.get("skipped") else ("PASS" if res["ok"] else "FAIL")
            print(f"[{state}] Optional Figure Renderer: {len(res.get('rendered') or [])} rendered")
            for err in res.get("errors") or []:
                print(f"  ERROR: {err}")
        return 0 if res["ok"] else 1
    except InputError as exc:
        if getattr(args, "json", False):
            print(dump_json({"ok": False, "error_type": "input_error", "message": str(exc)}, indent=2))
        else:
            sys.stderr.write(f"InputError: {exc}\n")
        return 2
    except OSError as exc:
        if getattr(args, "json", False):
            print(dump_json({"ok": False, "error_type": "os_error", "message": str(exc)}, indent=2))
        else:
            sys.stderr.write(f"OSError: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
