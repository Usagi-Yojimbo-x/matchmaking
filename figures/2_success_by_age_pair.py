# figed-template
# name: Success by age pairing (heatmap)
# category: Relationships & tables
# description: Success rate for every wife-age x husband-age pair, with the HW#1 band outlined.

import textwrap
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
from matplotlib.patches import Rectangle

# --- DATA ---
nan = float("nan")
ROWS = ['28', '29', '30', '31', '32', '33', '34', '35', '36', '37', '38', '39', '40', '41']     # wife's age
COLS = ['31', '32', '33', '34', '35', '36', '37', '38', '39', '40', '41', '42', '43', '44']  # husband's age
VALUES = [
    [100, 100, 100, 100, 100, 100, 100, 100, 100, nan, nan, nan, nan, nan],
    [100, 100, 100, 100, 100, 100, 100, 100, 100, nan, nan, nan, nan, nan],
    [100, 100, 100, 100, 100, 100, 100, 100, 100, nan, nan, nan, nan, nan],
    [100, 100, 100, 100, 100, 100, 100, 100, 100, nan, nan, nan, nan, nan],
    [100, 100, 100, 100, 100, 100, 100, 100, 100, nan, nan, nan, nan, nan],
    [100, 100, 100, 100, 100, 92, 83, 92, 95, 0, 0, 0, 0, 0],
    [100, 100, 100, 100, 100, 61, 70, 74, 88, 0, 0, 0, 0, 0],
    [100, 100, 100, 100, 100, 68, 68, 59, 92, 0, 0, 0, 0, 0],
    [100, 100, 100, 100, 100, 89, 79, 77, 95, 0, 0, 0, 0, 0],
    [nan, nan, nan, nan, nan, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [nan, nan, nan, nan, nan, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [nan, nan, nan, nan, nan, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [nan, nan, nan, nan, nan, 0, 0, 0, 0, 0, 0, 0, 0, 0],
    [nan, nan, nan, nan, nan, 0, 0, 0, 0, 0, 0, 0, 0, 0],
]  # success rate (%); nan = no couples with this age pair
BAND_ROWS = 9  # wives 36 or under
BAND_COLS = 9  # husbands 39 or under
BAND_LABEL = "age band: 93% success"
X_LABEL = "Husband's age at marriage"
Y_LABEL = "Wife's age at marriage"
TITLE = "Success happens only when both partners are inside the age band"
SUBTITLE = "Success rate (%) for each age pairing · course dataset, 4,051 couples · blank = no couples"

# --- STYLE ---
ACCENT = "#2F7D57"
LIGHT_TINT = "#F6F3EE"
EMPTY = "#FFFFFF"
DARK = "#16181D"
MUTED = "#6B6F78"
TITLE_SIZE = 13
SUBTITLE_SIZE = 9.5
LABEL_SIZE = 7.5

# --- PLOT ---
data = np.array(VALUES, dtype=float)  # NaN = no couples with this age pair
norm_data = data / 100.0

cmap = LinearSegmentedColormap.from_list("single_hue", [LIGHT_TINT, ACCENT])
cmap.set_bad(EMPTY)

fig, ax = plt.subplots(figsize=(6.4, 6.0), facecolor="white")
ax.set_facecolor("white")

ax.imshow(np.ma.masked_invalid(norm_data), cmap=cmap, vmin=0.0, vmax=1.0, aspect="auto")

for r in range(data.shape[0]):
    for c in range(data.shape[1]):
        if np.isnan(data[r, c]):
            continue
        shade = norm_data[r, c]
        txt_col = "white" if shade > 0.58 else DARK
        ax.text(
            c,
            r,
            f"{int(round(data[r, c]))}",
            ha="center",
            va="center",
            fontsize=LABEL_SIZE,
            fontweight="normal",
            color=txt_col,
        )

ax.set_xticks(np.arange(len(COLS)))
ax.set_xticklabels(COLS, fontsize=LABEL_SIZE, color=DARK)
ax.set_xlabel(X_LABEL, fontsize=LABEL_SIZE, color=MUTED, labelpad=8)
ax.xaxis.set_label_position("top")
ax.set_ylabel(Y_LABEL, fontsize=LABEL_SIZE, color=MUTED, labelpad=8)
ax.xaxis.tick_top()

ax.set_yticks(np.arange(len(ROWS)))
ax.set_yticklabels(ROWS, fontsize=LABEL_SIZE, color=DARK)
ax.tick_params(axis="both", length=0, pad=6)

for side in ("top", "right", "bottom", "left"):
    ax.spines[side].set_visible(False)

# Outline the HW#1 age band
ax.add_patch(Rectangle((-0.5, -0.5), BAND_COLS, BAND_ROWS, fill=False, edgecolor=DARK, linewidth=1.8))
ax.text(-0.4, BAND_ROWS - 0.2, BAND_LABEL, ha="left", va="top", fontsize=LABEL_SIZE + 1.5,
        color=ACCENT, fontweight="bold")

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
