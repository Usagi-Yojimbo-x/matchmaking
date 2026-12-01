# figed-template
# name: Cost per in-band woman by channel (SIMULATED)
# category: Compare categories
# description: Simulated acquisition cost per woman aged 36 or under, cheapest channel highlighted.

import textwrap
import matplotlib.pyplot as plt
import numpy as np

# --- DATA ---
CATEGORIES = ['Member referral', 'Instagram ads', 'Naver search ads', 'Wedding fairs', 'Corporate partnerships']
VALUES = [60, 77, 212, 352, 162]
HIGHLIGHT = "Member referral"
TITLE = "SIMULATED: Member referral is the cheapest way to sign up an in-band woman"
SUBTITLE = "Thousand won per woman aged 36 or under · invented data, the firm does not record channels yet"

# --- STYLE ---
ACCENT = "#7A4B9C"
GREY = "#D9D7D1"
DARK = "#16181D"
MUTED = "#6B6F78"
AXIS_COLOR = "#E3E1DB"
SHADE = "#F8EDEB"
WARN = "#B5473A"
TITLE_SIZE = 13
SUBTITLE_SIZE = 9.5
LABEL_SIZE = 9.5

# --- PLOT ---
order = np.argsort(VALUES)
cats = [CATEGORIES[i] for i in order]
vals = [VALUES[i] for i in order]
colors = [ACCENT if c == HIGHLIGHT else GREY for c in cats]

fig, ax = plt.subplots(figsize=(6.4, 3.6), facecolor="white")
ax.set_facecolor("white")

y = np.arange(len(cats))
bars = ax.barh(y, vals, height=0.62, color=colors, edgecolor="none")

for bar, cat, val in zip(bars, cats, vals):
    is_hi = cat == HIGHLIGHT
    ax.text(
        val + max(vals) * 0.018,
        bar.get_y() + bar.get_height() / 2,
        f"{val}k won",
        va="center",
        ha="left",
        fontsize=LABEL_SIZE,
        fontweight="bold" if is_hi else "normal",
        color=ACCENT if is_hi else MUTED,
    )

ax.set_yticks(y)
ax.set_yticklabels(cats, fontsize=LABEL_SIZE, color=DARK)
for tick, cat in zip(ax.get_yticklabels(), cats):
    if cat == HIGHLIGHT:
        tick.set_color(ACCENT)
        tick.set_fontweight("bold")

ax.set_xlim(0, max(vals) * 1.15)
ax.xaxis.set_visible(False)
ax.tick_params(axis="y", length=0, pad=6)

for side in ("top", "right", "bottom"):
    ax.spines[side].set_visible(False)
ax.spines["left"].set_color(AXIS_COLOR)
ax.spines["left"].set_linewidth(0.8)

title_txt = fig.text(0.04, 0.96, TITLE, fontsize=TITLE_SIZE, fontweight="bold", color=DARK, ha="left", va="top", wrap=True)
sub_txt = fig.text(0.04, 0.88, SUBTITLE, fontsize=SUBTITLE_SIZE, color=MUTED, ha="left", va="top", wrap=True)


def _layout_header():
    fig_w, fig_h = fig.get_size_inches()
    usable_pt = fig_w * 0.92 * 72.0
    t_wrapped = textwrap.fill(TITLE, width=max(18, int(usable_pt / (TITLE_SIZE * 0.64))))
    s_wrapped = textwrap.fill(SUBTITLE, width=max(24, int(usable_pt / (SUBTITLE_SIZE * 0.58)))) if SUBTITLE else ""
    title_txt.set_text(t_wrapped)
    sub_txt.set_text(s_wrapped)

    fig_h_pt = max(fig_h * 72.0, 1.0)
    t_lines = t_wrapped.count("\n") + 1
    s_lines = (s_wrapped.count("\n") + 1) if s_wrapped else 0
    top_y = 0.96
    t_h = t_lines * TITLE_SIZE * 1.25 / fig_h_pt
    sub_y = top_y - t_h - 5.0 / fig_h_pt
    s_h = s_lines * SUBTITLE_SIZE * 1.25 / fig_h_pt
    plot_top = max(0.45, min(0.90, sub_y - s_h - 8.0 / fig_h_pt))
    title_txt.set_position((0.04, top_y))
    sub_txt.set_position((0.04, sub_y))
    fig.set_layout_engine("tight", rect=(0.02, 0.02, 0.98, plot_top))


_orig_set_size = fig.set_size_inches


def _on_resize(*args, **kwargs):
    _orig_set_size(*args, **kwargs)
    _layout_header()


fig.set_size_inches = _on_resize
_layout_header()
