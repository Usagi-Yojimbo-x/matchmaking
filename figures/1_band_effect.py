# figed-template
# name: Age-band success (big number)
# category: Relationships & tables
# description: Headline success rate inside the HW#1 age band.

import textwrap
import matplotlib.pyplot as plt

# --- DATA ---
BIG_NUMBER = "93%"
HEADLINE = "of couples succeed when both partners are inside the age band"
SUPPORTING = "versus 0% when either partner is outside it (husband over 39 or wife over 36). This is the strongest pattern in the HW#1 data."
FOOTNOTE = "Course dataset (synthetic): 2,186 couples inside the band, 1,865 outside. Association, not proof of cause."

# --- STYLE ---
ACCENT = "#2F7D57"
DARK = "#16181D"
MUTED = "#6B6F78"
RULE_COLOR = "#E3E1DB"
BIG_SIZE = 60
HEADLINE_SIZE = 14
SUPPORTING_SIZE = 10.5
FOOTNOTE_SIZE = 8.5

# --- PLOT ---
fig, ax = plt.subplots(figsize=(6.4, 3.6), facecolor="white")
ax.set_facecolor("white")
ax.axis("off")

ax.text(0.06, 0.77, BIG_NUMBER, fontsize=BIG_SIZE, fontweight="bold", color=ACCENT, ha="left", va="center")
head_txt = ax.text(0.06, 0.56, HEADLINE, fontsize=HEADLINE_SIZE, fontweight="bold", color=DARK, ha="left", va="top", wrap=True)
supp_txt = ax.text(0.06, 0.45, SUPPORTING, fontsize=SUPPORTING_SIZE, color=MUTED, ha="left", va="top", wrap=True)

ax.plot([0.06, 0.94], [0.17, 0.17], color=RULE_COLOR, linewidth=0.8)
foot_txt = ax.text(0.06, 0.12, FOOTNOTE, fontsize=FOOTNOTE_SIZE, color=MUTED, ha="left", va="top", wrap=True)

ax.set_xlim(0, 1)
ax.set_ylim(0, 1)


def _layout_text():
    fig_w, fig_h = fig.get_size_inches()
    usable_pt = fig_w * 0.86 * 72.0
    h_wrapped = textwrap.fill(HEADLINE, width=max(18, int(usable_pt / (HEADLINE_SIZE * 0.64))))
    s_wrapped = textwrap.fill(SUPPORTING, width=max(24, int(usable_pt / (SUPPORTING_SIZE * 0.58))))
    f_wrapped = textwrap.fill(FOOTNOTE, width=max(28, int(usable_pt / (FOOTNOTE_SIZE * 0.58))))
    head_txt.set_text(h_wrapped)
    supp_txt.set_text(s_wrapped)
    foot_txt.set_text(f_wrapped)

    fig_h_pt = max(fig_h * 72.0, 1.0)
    h_lines = h_wrapped.count("\n") + 1
    head_y = 0.56
    head_h = h_lines * HEADLINE_SIZE * 1.30 / fig_h_pt
    supp_y = max(0.24, head_y - head_h - 6.0 / fig_h_pt)
    head_txt.set_position((0.06, head_y))
    supp_txt.set_position((0.06, supp_y))
    fig.set_layout_engine("tight", pad=0.2, rect=(0.0, 0.0, 1.0, 1.0))


_orig_set_size = fig.set_size_inches


def _on_resize(*args, **kwargs):
    _orig_set_size(*args, **kwargs)
    _layout_text()


fig.set_size_inches = _on_resize
_layout_text()
