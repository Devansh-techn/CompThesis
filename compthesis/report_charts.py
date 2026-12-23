"""Static charts for the PDF research report (matplotlib -> inline SVG).

One green carries our figures; forecasts, ranges and rivals are paler steps of it, and the price is a black line. No dual axes; direct labels where there are few series; text in text colours, never series colours.
"""
from __future__ import annotations

import io
from typing import Dict, List, Optional, Sequence

import logging
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

# The same colours as the web app (web/src/theme.css): one green for our figures, paler greens for forecasts, ranges and rivals.
S1, SOFT, PALE = "#236a4c", "#6ba386", "#a9c8b7"
INK, INK2, GRID, NEUTRAL, LIGHT = "#15231d", "#5d6c64", "#dde6dc", "#93a39a", "#c6d6cb"
FONT = "Source Sans 3"

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
_avail = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams.update({
    "font.family": FONT if FONT in _avail else "DejaVu Sans",
    "font.size": 8.5, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "svg.fonttype": "none", "figure.dpi": 100,
})


def _svg(fig) -> str:
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight", pad_inches=0.04, transparent=True)
    plt.close(fig)
    s = buf.getvalue()
    return s[s.index("<svg"):]


def price_vs_index(dates, stock, index, stock_name: str, index_name: str, w=3.4, h=1.9) -> str:
    base_s, base_i = stock[0], index[0]
    rs = [v / base_s * 100 for v in stock]
    ri = [v / base_i * 100 for v in index]
    fig, ax = plt.subplots(figsize=(w, h))
    ax.plot(dates, ri, color=NEUTRAL, lw=1.4)
    ax.plot(dates, rs, color=S1, lw=2.0)
    ax.axhline(100, color=INK2, lw=0.6, ls=(0, (2, 2)))
    ax.text(dates[-1], rs[-1], f"  {stock_name} {rs[-1] - 100:+.0f}%", color=INK, va="center", fontsize=7.5)
    ax.text(dates[-1], ri[-1], f"  {index_name} {ri[-1] - 100:+.0f}%", color=INK2, va="center", fontsize=7.5)
    ax.set_ylabel("Rebased to 100", fontsize=7.5)
    ax.tick_params(axis="x", labelsize=7)
    ax.grid(axis="x", visible=False)
    import matplotlib.dates as mdates
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.set_xlim(dates[0], dates[-1])
    return _svg(fig)


def hbar(labels: Sequence[str], values: Sequence[float], fmt: str = "{:.1f}%", w=3.3, h=1.4, color=S1,
         highlight: Optional[int] = None, xlabel: str = "", scale_pct=True) -> str:
    fig, ax = plt.subplots(figsize=(w, h))
    y = list(range(len(labels)))[::-1]
    cols = [color if (highlight is None or i == highlight) else LIGHT for i in range(len(labels))]
    vals = [v * 100 if scale_pct else v for v in values]
    ax.barh(y, vals, color=cols, height=0.6)
    for yy, v in zip(y, vals):
        ax.text(v, yy, "  " + fmt.format(v), va="center", fontsize=7.5, color=INK)
    ax.set_yticks(y, labels, fontsize=7.5)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, max(vals) * 1.25)
    ax.grid(axis="y", visible=False)
    ax.set_xticks([])
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=7.5)
    return _svg(fig)


def bars_actual_forecast(years: List[str], values: List[float], n_actual: int, ylabel: str, fmt="{:,.0f}",
                         w=3.4, h=1.8, label_every=1) -> str:
    fig, ax = plt.subplots(figsize=(w, h))
    cols = [S1 if i < n_actual else PALE for i in range(len(values))]
    ax.bar(range(len(values)), values, color=cols, width=0.62)
    for i, v in enumerate(values):
        if i % label_every == 0 or i == len(values) - 1:
            ax.text(i, v, fmt.format(v), ha="center", va="bottom", fontsize=6.5, color=INK)
    ax.set_xticks(range(len(years)), years, fontsize=6.8)
    ax.set_ylabel(ylabel, fontsize=7.5)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, max(values) * 1.15)
    return _svg(fig)


def line_actual_forecast(years: List[str], values: List[float], n_actual: int, ylabel: str, fmt="{:.1f}%",
                         w=3.4, h=1.8, pct=True) -> str:
    fig, ax = plt.subplots(figsize=(w, h))
    vals = [v * 100 if pct else v for v in values]
    x = list(range(len(vals)))
    ax.plot(x[:n_actual], vals[:n_actual], color=S1, lw=2, marker="o", ms=3.5)
    ax.plot(x[n_actual - 1:], vals[n_actual - 1:], color=S1, lw=2, ls=(0, (3, 2)), marker="o", ms=3.5, mfc="white")
    for i, v in enumerate(vals):
        ax.text(i, v, fmt.format(v), ha="center", va="bottom", fontsize=6.5, color=INK, transform=ax.transData)
    ax.set_xticks(x, years, fontsize=6.8)
    ax.set_ylabel(ylabel, fontsize=7.5)
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.35 + 0.5
    ax.set_ylim(lo - pad, hi + pad)
    ax.grid(axis="x", visible=False)
    return _svg(fig)


def quarterly_bars(labels: List[str], values: List[float], ylabel: str, w=3.4, h=1.8, highlight_last=True) -> str:
    fig, ax = plt.subplots(figsize=(w, h))
    cols = [LIGHT] * len(values)
    if highlight_last:
        cols[-2:] = [S1, S1]
    ax.bar(range(len(values)), [v * 100 for v in values], color=cols, width=0.62)
    for i, v in enumerate(values):
        ax.text(i, v * 100 + (0.3 if v >= 0 else -0.3), f"{v * 100:.1f}%", ha="center",
                va="bottom" if v >= 0 else "top", fontsize=6.5, color=INK)
    ax.axhline(0, color=INK2, lw=0.6)
    ax.set_xticks(range(len(labels)), labels, fontsize=6.3)
    ax.set_ylabel(ylabel, fontsize=7.5)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(min(0, min(values) * 100) - 1.5, max(values) * 100 * 1.2)
    return _svg(fig)


def football_field(rows: List[Dict], price: float, w=6.9, h=2.3) -> str:
    """rows: {label, low, high, mid (optional)}; vertical line at the current price."""
    fig, ax = plt.subplots(figsize=(w, h))
    n = len(rows)
    for i, r in enumerate(rows):
        y = n - 1 - i
        ax.barh(y, r["high"] - r["low"], left=r["low"], color=r.get("color", PALE), height=0.5)
        ax.text(r["low"], y, f"{r['low']:,.0f}  ", ha="right", va="center", fontsize=7, color=INK2)
        ax.text(r["high"], y, f"  {r['high']:,.0f}", ha="left", va="center", fontsize=7, color=INK2)
        if r.get("mid") is not None:
            ax.plot([r["mid"]], [y], marker="D", color=INK, ms=4.5)
            if r.get("mid_label", True):
                ax.text(r["mid"], y + 0.34, f"{r['mid']:,.0f}", ha="center", va="bottom", fontsize=6.8, color=INK)
    ax.axvline(price, color=INK, lw=1.6)
    ax.text(price, n - 0.45, f"Price {price:,.0f}", color=INK, fontsize=7.5, ha="center", va="bottom",
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.2})
    ax.set_yticks(range(n), [r["label"] for r in rows][::-1], fontsize=7.5)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Value per share (INR)", fontsize=7.5)
    lo = min(r["low"] for r in rows)
    hi = max(max(r["high"] for r in rows), price)
    ax.set_xlim(max(0, lo - (hi - lo) * 0.12), hi + (hi - lo) * 0.12)
    ax.set_ylim(-0.6, n - 0.1 + 0.5)
    return _svg(fig)


def peer_bars(names: List[str], values: List[float], subject_index: int, fmt: str, w=3.3, h=1.7,
              median: Optional[float] = None, xlabel: str = "") -> str:
    fig, ax = plt.subplots(figsize=(w, h))
    y = list(range(len(names)))[::-1]
    cols = [S1 if i == subject_index else LIGHT for i in range(len(names))]
    ax.barh(y, values, color=cols, height=0.6)
    for yy, v in zip(y, values):
        ax.text(v, yy, "  " + fmt.format(v), va="center", fontsize=7.2, color=INK)
    if median is not None:
        ax.axvline(median, color=INK2, lw=0.8, ls=(0, (2, 2)))
        ax.text(median, len(names) - 0.35, f"Peer median {fmt.format(median)}", fontsize=6.8, color=INK2, ha="center")
    ax.set_yticks(y, names, fontsize=7.3)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_xticks([])
    ax.set_xlim(0, max(values) * 1.3)
    ax.set_ylim(-0.6, len(names) - 0.1)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=7.5)
    return _svg(fig)


def ev_composition(parts: List[tuple], w=6.9, h=0.85) -> str:
    """Single stacked horizontal bar of EV components: [(label, value)]."""
    fig, ax = plt.subplots(figsize=(w, h))
    left = 0.0
    total = sum(v for _, v in parts)
    cols = [S1, SOFT, LIGHT]          # nearer years darker
    for i, (lab, v) in enumerate(parts):
        ax.barh(0, v, left=left, color=cols[i % 3], height=0.55, edgecolor="white", linewidth=2)
        ax.text(left + v / 2, 0.36, f"{lab}  {v / total:.0%}", ha="center", va="bottom", fontsize=7.2, color=INK)
        left += v
    ax.set_xlim(0, total)
    ax.set_ylim(-0.4, 0.75)
    ax.axis("off")
    return _svg(fig)
