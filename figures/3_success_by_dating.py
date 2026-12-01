# figed-template
# name: Success by dating length, by age band
# category: Change over time
# description: Success rate by months of dating for in-band couples vs the rest.

import textwrap
import matplotlib.pyplot as plt
import numpy as np

# --- DATA ---
MONTHS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12', '13', '14', '15', '16', '17', '18', '19', '20', '21', '22', '23', '24']  # months of dating before marriage (under 25; longer courtships are too rare)
SERIES = {
    "All couples": [0, 0, 0, 0, 0, 0, 23, 19, 24, 27, 43, 45, 57, 68, 70, 79, 84, 90, 95, 91, 95, 98, 97, 100],
    "Outside the band": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    "Both in age band": [0, 0, 0, 0, 0, 0, 81, 79, 85, 87, 91, 90, 94, 97, 95, 98, 99, 99, 99, 99, 100, 100, 100, 100],
}
HIGHLIGHT = "Both in age band"
LABEL_NUDGE = {"All couples": -9}  # move end labels apart where lines finish at the same value
X_LABEL = "Months of dating before marriage"
TITLE = "Dating longer helps only couples inside the age band"
SUBTITLE = "Success rate by months of dating · course dataset · couples outside the band stay at 0% however long they date"

# --- STYLE ---
ACCENT = "#2F7D57"
GREY = "#B9B6AE"
DARK = "#16181D"
MUTED = "#6B6F78"
AXIS_COLOR = "#E3E1DB"
SHADE = "#F8EDEB"
WARN = "#B5473A"
TITLE_SIZE = 13
SUBTITLE_SIZE = 9.5
LABEL_SIZE = 9.0

# --- PLOT ---
fig, ax = plt.subplots(figsize=(6.4, 3.6), facecolor="white")
ax.set_facecolor("white")

x = np.arange(len(MONTHS))

for name, vals in SERIES.items():
    is_hi = name == HIGHLIGHT
    ax.plot(
        x,
        vals,
        color=ACCENT if is_hi else GREY,
        linewidth=2.6 if is_hi else 1.5,
        zorder=3 if is_hi else 2,
    )
    if is_hi:
        ax.scatter([x[-1]], [vals[-1]], color=ACCENT, s=36, zorder=4)
    ax.text(
        x[-1] + 0.16,
        vals[-1] + LABEL_NUDGE.get(name, 0),
        f"{name} ({vals[-1]}%)",
        va="center",
        ha="left",
        fontsize=LABEL_SIZE,
        fontweight="bold" if is_hi else "normal",
        color=ACCENT if is_hi else MUTED,
    )

ax.set_xticks(x[::3])
ax.set_xticklabels(MONTHS[::3], fontsize=LABEL_SIZE, color=MUTED)
ax.set_xlabel(X_LABEL, fontsize=LABEL_SIZE, color=MUTED)
ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
ax.set_xlim(-0.4, len(MONTHS) - 1 + 6.5)
ax.set_ylim(-3, 108)
ax.tick_params(axis="both", colors=MUTED, labelsize=LABEL_SIZE, length=3, width=0.7)

for side in ("top", "right"):
    ax.spines[side].set_visible(False)
for side in ("left", "bottom"):
    ax.spines[side].set_color(AXIS_COLOR)
    ax.spines[side].set_linewidth(0.8)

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
