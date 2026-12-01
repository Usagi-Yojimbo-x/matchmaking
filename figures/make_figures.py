"""Write PBL #2 chart scripts from figed library templates, then render them.

Each chart starts from a built-in figed template (`figed lib show <id>`).
Only the DATA/STYLE blocks are replaced with our numbers from matchmaking.db,
plus a few small edits to the plot code (several highlighted bars, a shaded
"outside the age band" zone). The scripts stay valid figed templates, so you
can open and tweak them in the figed editor afterwards.

Run from this folder:
    FIGED_PYTHON=/opt/anaconda3/bin/python python3 make_figures.py
"""

import json
import os
import sqlite3
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB = HERE.parent / "matchmaking.db"
OUT = HERE / "png"

# Same palette as the web dashboard
STYLE = {
    "wife": "#D27A2C", "husband": "#2B5F8E", "sim": "#7A4B9C", "green": "#2F7D57",
    "grey": "#D9D7D1", "dark": "#16181D", "muted": "#6B6F78", "axis": "#E3E1DB",
    "shade": "#F8EDEB", "warn": "#B5473A",
}


def q(sql):
    with sqlite3.connect(DB) as con:
        return con.execute(sql).fetchall()


def template(tid):
    raw = subprocess.run(["figed", "lib", "show", tid, "--json"], check=True, capture_output=True, text=True).stdout
    return json.loads(raw)["script"]


def replace_head(script, name, category, description, data_style):
    """Swap the metadata header and the DATA + STYLE blocks; keep the PLOT block."""
    plot = script[script.index("# --- PLOT ---"):]
    imports = script[script.index("import"):script.index("# --- DATA ---")]
    head = f"# figed-template\n# name: {name}\n# category: {category}\n# description: {description}\n\n"
    return head + imports + data_style.strip() + "\n\n" + plot


def patch(script, pairs):
    for old, new in pairs:
        assert old in script, f"template changed, cannot find: {old[:60]}"
        script = script.replace(old, new)
    return script


def style_block(accent, label_size=9.5):
    s = STYLE
    return f"""# --- STYLE ---
ACCENT = "{accent}"
GREY = "{s['grey']}"
DARK = "{s['dark']}"
MUTED = "{s['muted']}"
AXIS_COLOR = "{s['axis']}"
SHADE = "{s['shade']}"
WARN = "{s['warn']}"
TITLE_SIZE = 13
SUBTITLE_SIZE = 9.5
LABEL_SIZE = {label_size}"""


# ---------------------------------------------------------------- age grid (heatmap_table)

HEATMAP_PATCHES = [
    # success rates are already 0-100, so scale once; NaN = no couples with that age pair
    ("""data = np.array(VALUES, dtype=float)
# Normalize quarterly columns separately from the summary column so quarterly variation stays readable
norm_data = np.zeros_like(data)
q_vals = data[:, :-1]
norm_data[:, :-1] = (q_vals - q_vals.min()) / max(q_vals.max() - q_vals.min(), 1e-9)
fy_vals = data[:, -1]
norm_data[:, -1] = (fy_vals - fy_vals.min()) / max(fy_vals.max() - fy_vals.min(), 1e-9)
""", """data = np.array(VALUES, dtype=float)  # NaN = no couples with this age pair
norm_data = data / 100.0
"""),
    ('cmap = LinearSegmentedColormap.from_list("single_hue", [LIGHT_TINT, ACCENT])',
     'cmap = LinearSegmentedColormap.from_list("single_hue", [LIGHT_TINT, ACCENT])\ncmap.set_bad(EMPTY)'),
    ("fig, ax = plt.subplots(figsize=(6.4, 3.6), facecolor=\"white\")",
     "fig, ax = plt.subplots(figsize=(6.4, 6.0), facecolor=\"white\")"),
    ("ax.imshow(norm_data, cmap=cmap", "ax.imshow(np.ma.masked_invalid(norm_data), cmap=cmap"),
    ("""        shade = norm_data[r, c]
        txt_col""", """        if np.isnan(data[r, c]):
            continue
        shade = norm_data[r, c]
        txt_col"""),
    ('fontweight="bold" if (c == data.shape[1] - 1 or shade > 0.72) else "normal",',
     'fontweight="normal",'),
    ('ax.set_xticklabels(COLS, fontsize=LABEL_SIZE, fontweight="bold", color=DARK)',
     'ax.set_xticklabels(COLS, fontsize=LABEL_SIZE, color=DARK)\n'
     'ax.set_xlabel(X_LABEL, fontsize=LABEL_SIZE, color=MUTED, labelpad=8)\n'
     'ax.xaxis.set_label_position("top")\n'
     'ax.set_ylabel(Y_LABEL, fontsize=LABEL_SIZE, color=MUTED, labelpad=8)'),
    ("""# Subtle white gap before the summary column
ax.axvline(len(COLS) - 1.5, color="white", linewidth=3.0)
""", """# Outline the HW#1 age band
ax.add_patch(Rectangle((-0.5, -0.5), BAND_COLS, BAND_ROWS, fill=False, edgecolor=DARK, linewidth=1.8))
ax.text(-0.4, BAND_ROWS - 0.2, BAND_LABEL, ha="left", va="top", fontsize=LABEL_SIZE + 1.5,
        color=ACCENT, fontweight="bold")
"""),
    ("import numpy as np", "import numpy as np\nfrom matplotlib.patches import Rectangle"),
]


def age_grid_chart():
    rows = q("""SELECT wife_age, husband_age, ROUND(AVG(success) * 100) FROM couples GROUP BY 1, 2""")
    wives = sorted({w for w, _, _ in rows})
    husbands = sorted({h for _, h, _ in rows})
    rate = {(w, h): r for w, h, r in rows}
    grid = [[rate.get((w, h), float("nan")) for h in husbands] for w in wives]
    grid_txt = "[\n" + "".join("    [" + ", ".join("nan" if v != v else f"{v:.0f}" for v in row) + "],\n" for row in grid) + "]"
    (inside,), = [q("SELECT ROUND(AVG(success) * 100) FROM couples WHERE husband_age <= 39 AND wife_age <= 36")[0]]
    data = f"""# --- DATA ---
nan = float("nan")
ROWS = {[str(w) for w in wives]}     # wife's age
COLS = {[str(h) for h in husbands]}  # husband's age
VALUES = {grid_txt}  # success rate (%); nan = no couples with this age pair
BAND_ROWS = {sum(w <= 36 for w in wives)}  # wives 36 or under
BAND_COLS = {sum(h <= 39 for h in husbands)}  # husbands 39 or under
BAND_LABEL = "age band: {inside:.0f}% success"
X_LABEL = "Husband's age at marriage"
Y_LABEL = "Wife's age at marriage"
TITLE = "Success happens only when both partners are inside the age band"
SUBTITLE = "Success rate (%) for each age pairing · course dataset, 4,051 couples · blank = no couples"
"""
    style = f"""# --- STYLE ---
ACCENT = "{STYLE['green']}"
LIGHT_TINT = "#F6F3EE"
EMPTY = "#FFFFFF"
DARK = "{STYLE['dark']}"
MUTED = "{STYLE['muted']}"
TITLE_SIZE = 13
SUBTITLE_SIZE = 9.5
LABEL_SIZE = 7.5"""
    s = replace_head(template("heatmap_table"), "Success by age pairing (heatmap)", "Relationships & tables",
                     "Success rate for every wife-age x husband-age pair, with the HW#1 band outlined.",
                     data + "\n" + style)
    return patch(s, HEATMAP_PATCHES)


# ---------------------------------------------------------------- dating (line_highlight)

LINE_PATCHES = [
    ("ax.set_xticks(x)\nax.set_xticklabels(MONTHS, fontsize=LABEL_SIZE, color=MUTED)",
     "ax.set_xticks(x[::3])\nax.set_xticklabels(MONTHS[::3], fontsize=LABEL_SIZE, color=MUTED)\n"
     "ax.set_xlabel(X_LABEL, fontsize=LABEL_SIZE, color=MUTED)\n"
     "ax.yaxis.set_major_formatter(lambda v, _: f\"{v:.0f}%\")"),
    ("ax.set_ylim(0, max(max(v) for v in SERIES.values()) * 1.15)", "ax.set_ylim(-3, 108)"),
    ("        x[-1] + 0.16,\n        vals[-1],", "        x[-1] + 0.16,\n        vals[-1] + LABEL_NUDGE.get(name, 0),"),
    ('f"{name} ({vals[-1]})" if is_hi else name,', 'f"{name} ({vals[-1]}%)",'),
    ("ax.set_xlim(-0.2, len(MONTHS) - 1 + 1.85)", "ax.set_xlim(-0.4, len(MONTHS) - 1 + 6.5)"),
]


def dating_line_chart():
    rows = q("""SELECT CAST(months_dating AS INT) m,
                ROUND(AVG(CASE WHEN husband_age <= 39 AND wife_age <= 36 THEN success END) * 100),
                ROUND(AVG(CASE WHEN NOT (husband_age <= 39 AND wife_age <= 36) THEN success END) * 100),
                ROUND(AVG(success) * 100)
             FROM couples WHERE months_dating < 25 GROUP BY m ORDER BY m""")
    months = [str(m) for m, *_ in rows]
    inside = [int(r[1]) if r[1] is not None else 0 for r in rows]
    outside = [int(r[2]) if r[2] is not None else 0 for r in rows]
    everyone = [int(r[3]) for r in rows]
    data = f"""# --- DATA ---
MONTHS = {months}  # months of dating before marriage (under 25; longer courtships are too rare)
SERIES = {{
    "All couples": {everyone},
    "Outside the band": {outside},
    "Both in age band": {inside},
}}
HIGHLIGHT = "Both in age band"
LABEL_NUDGE = {{"All couples": -9}}  # move end labels apart where lines finish at the same value
X_LABEL = "Months of dating before marriage"
TITLE = "Dating longer helps only couples inside the age band"
SUBTITLE = "Success rate by months of dating · course dataset · couples outside the band stay at 0% however long they date"
"""
    s = replace_head(template("line_highlight"), "Success by dating length, by age band", "Change over time",
                     "Success rate by months of dating for in-band couples vs the rest.",
                     data + "\n" + style_block(STYLE["green"], 9.0).replace('GREY = "#D9D7D1"', 'GREY = "#B9B6AE"'))
    return patch(s, LINE_PATCHES)


# ---------------------------------------------------------------- horizontal bars

def horizontal(name, description, cats, vals, highlight, title, subtitle, color, fmt):
    data = f"""# --- DATA ---
CATEGORIES = {cats}
VALUES = {vals}
HIGHLIGHT = "{highlight}"
TITLE = "{title}"
SUBTITLE = "{subtitle}"
"""
    s = replace_head(template("bar_horizontal_highlight"), name, "Compare categories", description,
                     data + "\n" + style_block(color))
    return patch(s, [('f"{val}",', f'f"{fmt}",')])


def channel_chart():
    rows = q("""SELECT c.channel_name,
                ROUND(c.cost_per_signup_k * COUNT(*) * 1.0 / SUM(m.gender = 'F' AND m.age <= 36))
                FROM sim_members m JOIN sim_channels c USING (channel_id) GROUP BY c.channel_id""")
    # the template sorts ascending and puts the largest at the top; we want cheapest on top
    best = min(rows, key=lambda r: r[1])[0]
    return horizontal("Cost per in-band woman by channel (SIMULATED)",
                      "Simulated acquisition cost per woman aged 36 or under, cheapest channel highlighted.",
                      [r[0] for r in rows], [int(r[1]) for r in rows], best,
                      f"SIMULATED: {best} is the cheapest way to sign up an in-band woman",
                      "Thousand won per woman aged 36 or under · invented data, the firm does not record channels yet",
                      STYLE["sim"], "{val}k won")


def supply_chart():
    w, m = q("SELECT SUM(wife_age <= 36), SUM(husband_age <= 39) FROM couples")[0]
    return horizontal("In-band women vs men", "Supply of in-band members by gender.",
                      ["Women aged 36 or under", "Men aged 39 or under"], [w, m], "Women aged 36 or under",
                      f"Women are the short side of the market ({m - w:,} fewer)",
                      "In-band members in the course dataset (married couples only)",
                      STYLE["wife"], "{val:,}")


# ---------------------------------------------------------------- big number

def band_chart():
    (in_rate, in_n), = q(f"SELECT ROUND(AVG(success) * 100), COUNT(*) FROM couples WHERE husband_age <= 39 AND wife_age <= 36")
    (out_rate, out_n), = q(f"SELECT ROUND(AVG(success) * 100), COUNT(*) FROM couples WHERE NOT (husband_age <= 39 AND wife_age <= 36)")
    data = f"""# --- DATA ---
BIG_NUMBER = "{in_rate:.0f}%"
HEADLINE = "of couples succeed when both partners are inside the age band"
SUPPORTING = "versus {out_rate:.0f}% when either partner is outside it (husband over 39 or wife over 36). This is the strongest pattern in the HW#1 data."
FOOTNOTE = "Course dataset (synthetic): {in_n:,} couples inside the band, {out_n:,} outside. Association, not proof of cause."
"""
    style = f"""# --- STYLE ---
ACCENT = "{STYLE['green']}"
DARK = "{STYLE['dark']}"
MUTED = "{STYLE['muted']}"
RULE_COLOR = "{STYLE['axis']}"
BIG_SIZE = 60
HEADLINE_SIZE = 14
SUPPORTING_SIZE = 10.5
FOOTNOTE_SIZE = 8.5"""
    return replace_head(template("big_number"), "Age-band success (big number)", "Relationships & tables",
                        "Headline success rate inside the HW#1 age band.", data + "\n" + style)


CHARTS = {
    "1_band_effect": band_chart,
    "2_success_by_age_pair": age_grid_chart,
    "3_success_by_dating": dating_line_chart,
    "4_inband_supply": supply_chart,
    "5_channel_cost_SIMULATED": channel_chart,
}


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    env = {**os.environ, "FIGED_PYTHON": os.environ.get("FIGED_PYTHON", "/opt/anaconda3/bin/python")}
    for name, build in CHARTS.items():
        script = HERE / f"{name}.py"
        script.write_text(build())
        subprocess.run(["figed", "lib", "render", str(script), "-o", str(OUT / f"{name}.png")],
                       check=True, capture_output=True, env=env)
        print("rendered", name)
