"""
app.py
Streamlit dashboard for the NHL pipeline. Reads ONLY the Gold CSVs
(gold/tableau/*.csv) from the Azure storage account.

Run it:  streamlit run app.py   (from inside the dashboard/ folder)
"""

import html

import altair as alt
import pandas as pd
import streamlit as st
from adlfs import AzureBlobFileSystem

GOLD_CSV_FOLDER = "gold/tableau"      # where gold.py writes the CSVs
HEADSHOT_SEASON = "20262027"          # NHL season folder for player photos (2026-27)


def headshot_url(team, player_id):
    """Link to a player's official NHL headshot."""
    return f"https://assets.nhle.com/mugs/nhl/{HEADSHOT_SEASON}/{team}/{int(player_id)}.png"

st.set_page_config(page_title="The Lineup Lab", layout="wide")

# ---------- Color scheme ----------
# One set of colors for light mode and one for dark mode.
# hot = goal-light red, cold = ice blue, blue = main accent, gold = extra accent.
THEMES = {
    "light": {
        "bg": "#F4F7FB", "card": "#FFFFFF", "text": "#0B1F3A",
        "muted": "#5B6B82", "border": "#DCE3EE",
        "blue": "#1D4ED8", "hot": "#D62839", "cold": "#0284C7", "gold": "#B7791F",
    },
    "dark": {
        "bg": "#0B1220", "card": "#152038", "text": "#E8EEF7",
        "muted": "#94A3B8", "border": "#24324F",
        "blue": "#60A5FA", "hot": "#FF5A5F", "cold": "#38BDF8", "gold": "#F6C453",
    },
}


@st.cache_data(ttl=600)               # re-read from Azure at most every 10 minutes
def load_table(name):
    """Read one Gold CSV from the storage account. The account name and key
    come from .streamlit/secrets.toml, never from the code."""
    fs = AzureBlobFileSystem(
        account_name=st.secrets["STORAGE_ACCOUNT"],
        account_key=st.secrets["STORAGE_KEY"],
    )
    with fs.open(f"{GOLD_CSV_FOLDER}/{name}.csv") as f:
        return pd.read_csv(f)


def apply_theme(c):
    """Paint the page with the chosen color set (c = one entry of THEMES)."""
    st.markdown(f"""
    <style>
      .stApp {{ background-color: {c['bg']}; color: {c['text']}; }}
      [data-testid="stHeader"] {{ background: transparent; }}
      [data-testid="stSidebar"] {{ background-color: {c['card']}; }}
      h1, h2, h3, h4, p, label {{ color: {c['text']} !important; }}
      [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{
          color: {c['muted']} !important; }}

      .app-pill {{ display: inline-block; background: {c['blue']}; color: #FFFFFF;
                   font-size: 0.8rem; font-weight: 700; letter-spacing: 0.12em;
                   text-transform: uppercase; padding: 0.35rem 0.75rem;
                   border-radius: 6px; }}
      .app-title {{ font-size: 3.5rem; font-weight: 800; line-height: 1.1;
                    color: {c['text']}; margin: 0.6rem 0 0.4rem 0; }}
      .app-subtitle {{ font-size: 1rem; color: {c['muted']}; margin: 0 0 1.5rem 0; }}

      .kpi-card {{ background: {c['card']}; border: 1px solid {c['border']};
                   border-radius: 14px; padding: 1.1rem 1.3rem; min-height: 150px;
                   box-shadow: 0 2px 8px rgba(0,0,0,0.06); }}
      .kpi-label {{ font-size: 1.15rem; font-weight: 600; color: {c['muted']}; }}
      .kpi-value {{ font-size: 2rem; font-weight: 800; line-height: 1.3;
                    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
      .rink-wrap {{ background: {c['card']}; border: 1px solid {c['border']};
                    border-radius: 16px; padding: 0.8rem; }}
      .rink-wrap svg {{ width: 100%; height: auto; display: block; }}
      .lineup-total {{ background: {c['card']}; border: 1px solid {c['border']};
                       border-radius: 12px; padding: 0.8rem 1rem; margin-top: 1rem;
                       font-size: 1.05rem; color: {c['text']}; }}
      .lineup-note {{ font-size: 0.875rem; color: {c['muted']}; margin-top: 0.5rem; }}
      .section-q {{ font-size: 1rem; color: {c['muted']}; margin: -0.6rem 0 0.8rem 0; }}
      .takeaway {{ background: {c['card']}; border: 1px solid {c['border']};
                   border-left: 5px solid var(--accent); border-radius: 10px;
                   padding: 0.8rem 1rem; margin: 0.6rem 0 1.4rem 0; color: {c['text']}; }}
      .takeaway b {{ color: {c['text']}; }}
      .takeaway div + div {{ margin-top: 0.45rem; }}
      .compare-table {{ width: 100%; border-collapse: collapse; background: {c['card']};
                        border: 1px solid {c['border']}; border-radius: 10px; overflow: hidden; }}
      .compare-table th, .compare-table td {{ padding: 0.55rem 0.9rem; text-align: center;
                        border-bottom: 1px solid {c['border']}; color: {c['text']}; }}
      .compare-table th {{ font-size: 1.05rem; }}
      .compare-table td.metric {{ text-align: left; color: {c['muted']}; }}
      .kpi-detail {{ font-size: 0.95rem; color: {c['muted']}; margin-top: 0.2rem; }}
    </style>
    """, unsafe_allow_html=True)


def kpi_card(col, label, value, detail, color):
    """Draw one KPI card: label on top, big value in its color, small detail line.
    value may already contain HTML (used by the Hot vs. Cold card)."""
    col.markdown(f"""
    <div class="kpi-card">
      <div class="kpi-label">{label}</div>
      <div class="kpi-value" style="color:{color}">{value}</div>
      <div class="kpi-detail">{detail}</div>
    </div>
    """, unsafe_allow_html=True)


def signed(x, digits=1):
    """Format a number with a + or - sign, e.g. +0.9 or -1.2."""
    return f"{x:+.{digits}f}"


form = load_table("player_form")
team_daily = load_table("team_daily")
opp_pos = load_table("opponent_vs_position")
games = load_table("skater_games")

# ---------- Header: label + light/dark switch, then title, then subtitle ----------
top_left, top_right = st.columns([5, 1])
dark = top_right.toggle("Dark mode", key="dark_mode")
colors = THEMES["dark"] if dark else THEMES["light"]
apply_theme(colors)

as_of = pd.to_datetime(form["as_of_date"].max())
as_of_text = f"{as_of:%b} {as_of.day}"          # e.g. "Nov 23"

top_left.markdown('<span class="app-pill">Fantasy Hockey Hub</span>', unsafe_allow_html=True)
st.markdown('<div class="app-title">The Lineup Lab</div>', unsafe_allow_html=True)
st.markdown(
    f'<div class="app-subtitle">Find your edge &nbsp;·&nbsp; Data through {as_of_text}'
    f' &nbsp;·&nbsp; Hot players, soft matchups, rising ice time</div>',
    unsafe_allow_html=True,
)

# ---------- Filters (sidebar) ----------
teams = sorted(team_daily["team"].unique())
team_pick = st.sidebar.multiselect("Team", teams)
positions = ["C", "L", "R", "D"]
pos_pick = st.sidebar.multiselect("Position", positions)

# Player rows that match the filters (used by the cards and the Q1 table)
f = form.copy()
if team_pick:
    f = f[f["team"].isin(team_pick)]
if pos_pick:
    f = f[f["position"].isin(pos_pick)]

# Matchup rows only follow the Position filter (Team would mean "my team",
# but a matchup is about the opponent, so Team is not applied here)
m = opp_pos if not pos_pick else opp_pos[opp_pos["position"].isin(pos_pick)]

# ---------- KPI cards ----------
c1, c2, c3, c4 = st.columns(4)

# Card 1: hottest skater = biggest jump in points per game (last 7 days vs. season)
if f.empty:
    kpi_card(c1, "Hottest Skater", "None", "No skaters match the filters", colors["hot"])
else:
    hot = f.loc[f["ppg_change"].idxmax()]
    kpi_card(c1, "Hottest Skater", html.escape(hot["skater_name"]),
             f"{hot['team']} · {signed(hot['ppg_change'])} points per game vs. season",
             colors["hot"])

# Card 2: softest matchup = opponent allowing the most points per game.
# A team plays at most once a day, so games = number of different dates.
if m.empty:
    kpi_card(c2, "Softest Matchup", "None", "No matchup data", colors["gold"])
else:
    allowed = m.groupby("opponent").agg(points=("points_allowed", "sum"),
                                        games=("game_date", "nunique"))
    allowed["per_game"] = allowed["points"] / allowed["games"]
    soft = allowed["per_game"].idxmax()
    who = "to " + "/".join(pos_pick) if pos_pick else "to skaters"
    kpi_card(c2, "Softest Matchup", soft,
             f"Allows {allowed.loc[soft, 'per_game']:.1f} points per game {who}",
             colors["gold"])

# Card 3: biggest ice-time jump (only players who played in the last 7 days)
recent = f[f["last7_games"] > 0].copy()
if recent.empty:
    kpi_card(c3, "Biggest Ice-Time Jump", "None", "No recent games", colors["blue"])
else:
    recent["toi_change"] = recent["last7_avg_toi_min"] - recent["season_avg_toi_min"]
    riser = recent.loc[recent["toi_change"].idxmax()]
    kpi_card(c3, "Biggest Ice-Time Jump", html.escape(riser["skater_name"]),
             f"{riser['team']} · {signed(riser['toi_change'])} minutes per game vs. season",
             colors["blue"])

# Card 4: how many skaters are hot vs. cold (two colored numbers)
n_hot = int((f["form"] == "hot").sum())
n_cold = int((f["form"] == "cold").sum())
hot_cold = (f'<span style="color:{colors["hot"]}">{n_hot}</span>'
            f'<span style="color:{colors["muted"]}"> / </span>'
            f'<span style="color:{colors["cold"]}">{n_cold}</span>')
kpi_card(c4, "Hot vs. Cold", hot_cold,
         "Skaters heating up vs. cooling off", colors["text"])

# ---------- Build Your Lineup (rink board) ----------
# 2 forward lines (LW-C-RW) and 2 defense pairs. Each entry: (slot id, data position, label)
SLOTS = [("LW1", "L", "LW"), ("C1", "C", "C"), ("RW1", "R", "RW"),
         ("LW2", "L", "LW"), ("C2", "C", "C"), ("RW2", "R", "RW"),
         ("D1", "D", "D"), ("D2", "D", "D"), ("D3", "D", "D"), ("D4", "D", "D")]
players = form.set_index("player_id")          # the board always uses every skater
for slot_id, _, _ in SLOTS:
    st.session_state.setdefault(f"slot_{slot_id}", None)


def auto_fill():
    """Fill every spot with the best recent scorer (last 7 days) at that position,
    never using the same player twice."""
    used = set()
    for slot_id, pos, _ in SLOTS:
        pool = players[(players["position"] == pos) & (~players.index.isin(used))]
        best = None if pool.empty else int(pool["last7_points_per_game"].idxmax())
        st.session_state[f"slot_{slot_id}"] = best
        if best is not None:
            used.add(best)


def reset_lineup():
    """Empty every spot on the board."""
    for slot_id, _, _ in SLOTS:
        st.session_state[f"slot_{slot_id}"] = None


def player_label(pid):
    """Text shown for a player in the dropdowns."""
    if pid is None:
        return "Pick a player"
    p = players.loc[pid]
    tag = {"hot": " · Hot", "cold": " · Cold"}.get(p["form"], "")
    return f"{p['skater_name']} ({p['team']}) · {p['last7_points_per_game']:.1f} PPG{tag}"


def slot_options(slot_id, pos):
    """Players for one spot: only that position, best recent scorers first,
    leaving out anyone already placed in another spot."""
    key = f"slot_{slot_id}"
    taken = {st.session_state[f"slot_{s}"] for s, _, _ in SLOTS if s != slot_id} - {None}
    pool = players[(players["position"] == pos) & (~players.index.isin(taken))]
    options = [None] + pool.sort_values("last7_points_per_game", ascending=False).index.tolist()
    if st.session_state[key] not in options:      # e.g. the data changed since last time
        st.session_state[key] = None
    return options


# Where each spot sits on the rink drawing (x, y in a 1000 x 500 box).
# Left half = Line 1 + Pair 1, right half = Line 2 + Pair 2 (mirrored).
RINK_SPOTS = {
    "LW1": (385, 105), "C1": (385, 250), "RW1": (385, 395), "D1": (225, 175), "D2": (225, 325),
    "LW2": (615, 105), "C2": (615, 250), "RW2": (615, 395), "D3": (775, 175), "D4": (775, 325),
}


def rink_text(x, y, text, size, color, weight=400):
    """Text on the rink, drawn twice: a thick ice-colored copy behind it, so rink
    lines don't cut through the letters, then the real text on top."""
    common = f'x="{x}" y="{y}" text-anchor="middle" font-size="{size}" font-weight="{weight}"'
    return (f'<text {common} fill="#F7FAFC" stroke="#F7FAFC" stroke-width="5">{text}</text>'
            f'<text {common} fill="{color}">{text}</text>')


ICE = {"ice": "#F7FAFC", "board": "#1F2937", "red": "#C8102E", "blue": "#1D4ED8",
       "text": "#0B1F3A", "muted": "#5B6B82", "hot": "#D62839", "cold": "#0284C7", "steady": "#5B6B82"}


def rink_svg():
    """Draw the rink with every lineup spot on it. Each spot is a circle with the
    position inside, colored by form (red hot, blue cold, gray steady), and the
    player's name and team under it. Empty spots are dashed outlines."""
    lines = f"""
      <rect x="10" y="10" width="980" height="480" rx="120" fill="{ICE['ice']}" stroke="{ICE['board']}" stroke-width="6"/>
      <line x1="70" y1="22" x2="70" y2="478" stroke="{ICE['red']}" stroke-width="3"/>
      <line x1="930" y1="22" x2="930" y2="478" stroke="{ICE['red']}" stroke-width="3"/>
      <line x1="340" y1="10" x2="340" y2="490" stroke="{ICE['blue']}" stroke-width="10" opacity="0.8"/>
      <line x1="660" y1="10" x2="660" y2="490" stroke="{ICE['blue']}" stroke-width="10" opacity="0.8"/>
      <line x1="500" y1="10" x2="500" y2="490" stroke="{ICE['red']}" stroke-width="8" opacity="0.8"/>
      <circle cx="500" cy="250" r="75" fill="none" stroke="{ICE['blue']}" stroke-width="3" opacity="0.8"/>
      <circle cx="500" cy="250" r="6" fill="{ICE['blue']}"/>
      <path d="M70 215 A35 35 0 0 1 70 285" fill="#DBEAFE" stroke="{ICE['red']}" stroke-width="2"/>
      <path d="M930 215 A35 35 0 0 0 930 285" fill="#DBEAFE" stroke="{ICE['red']}" stroke-width="2"/>
      <rect x="48" y="230" width="22" height="40" rx="6" fill="none" stroke="{ICE['board']}" stroke-width="4"/>
      <rect x="930" y="230" width="22" height="40" rx="6" fill="none" stroke="{ICE['board']}" stroke-width="4"/>
    """
    for cx in (170, 830):
        for cy in (130, 370):
            lines += (f'<circle cx="{cx}" cy="{cy}" r="62" fill="none" stroke="{ICE["red"]}" '
                      f'stroke-width="3" opacity="0.6"/><circle cx="{cx}" cy="{cy}" r="6" fill="{ICE["red"]}"/>')
    lines += (f'<text x="250" y="40" text-anchor="middle" font-size="15" font-weight="700" '
              f'letter-spacing="2" fill="{ICE["muted"]}">LINE 1 · PAIR 1</text>'
              f'<text x="750" y="40" text-anchor="middle" font-size="15" font-weight="700" '
              f'letter-spacing="2" fill="{ICE["muted"]}">LINE 2 · PAIR 2</text>')

    for slot_id, pos, label in SLOTS:
        x, y = RINK_SPOTS[slot_id]
        pid = st.session_state[f"slot_{slot_id}"]
        if pid is None:
            lines += (f'<circle cx="{x}" cy="{y}" r="27" fill="#FFFFFF" stroke="{ICE["muted"]}" '
                      f'stroke-width="2.5" stroke-dasharray="6 5"/>'
                      f'<text x="{x}" y="{y + 6}" text-anchor="middle" font-size="16" font-weight="700" '
                      f'fill="{ICE["muted"]}">{label}</text>'
                      + rink_text(x, y + 48, "Open", 14, ICE["muted"]))
        else:
            p = players.loc[pid]
            fill = ICE.get(p["form"], ICE["steady"])
            last = html.escape(p["skater_name"].split(" ", 1)[-1])
            # Ring in the form color, the photo inside it, and a small position badge.
            # The position is also written under the photo, so it still shows if a photo is missing.
            lines += (f'<clipPath id="clip_{slot_id}"><circle cx="{x}" cy="{y}" r="25"/></clipPath>'
                      f'<circle cx="{x}" cy="{y}" r="30" fill="{fill}"/>'
                      f'<circle cx="{x}" cy="{y}" r="25" fill="#E5E7EB"/>'
                      f'<text x="{x}" y="{y + 6}" text-anchor="middle" font-size="16" font-weight="800" '
                      f'fill="{ICE["muted"]}">{label}</text>'
                      f'<image href="{headshot_url(p["team"], pid)}" x="{x - 25}" y="{y - 25}" '
                      f'width="50" height="50" clip-path="url(#clip_{slot_id})" '
                      f'preserveAspectRatio="xMidYMid slice"/>'
                      f'<circle cx="{x + 22}" cy="{y + 21}" r="12" fill="{ICE["board"]}" stroke="#FFFFFF" stroke-width="2"/>'
                      f'<text x="{x + 22}" y="{y + 25.5}" text-anchor="middle" font-size="10.5" font-weight="800" '
                      f'fill="#FFFFFF">{label}</text>'
                      + rink_text(x, y + 50, last, 16, ICE["text"], 800)
                      + rink_text(x, y + 68, f'{p["team"]} · {p["last7_points_per_game"]:.1f} PPG',
                                  12.5, ICE["muted"]))
    lines = "".join(part.strip() for part in lines.splitlines())   # one line, so Markdown keeps it as HTML
    return (f'<div class="rink-wrap"><svg viewBox="0 0 1000 500" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="Source Sans Pro, sans-serif">{lines}</svg></div>')


st.header("Build Your Lineup")
b1, b2, _ = st.columns([1, 1, 4])
b1.button("Auto-fill", on_click=auto_fill, use_container_width=True)
b2.button("Reset", on_click=reset_lineup, use_container_width=True)

# Build the dropdown options first, so the rink drawing matches what is selected
opts = {slot_id: slot_options(slot_id, pos) for slot_id, pos, _ in SLOTS}
rink_spot = st.empty()            # the rink goes here, drawn after the dropdowns update

legend = (f'<span style="color:{colors["hot"]};font-weight:700">Red</span> = hot, '
          f'<span style="color:{colors["cold"]};font-weight:700">blue</span> = cold, '
          f'gray = steady, dashed = open spot')
st.markdown(f'<div class="lineup-note">{legend}</div>', unsafe_allow_html=True)

left, right = st.columns(2)
for col, unit, group in [(left, "Line 1 · Pair 1", SLOTS[0:3] + SLOTS[6:8]),
                         (right, "Line 2 · Pair 2", SLOTS[3:6] + SLOTS[8:10])]:
    col.subheader(unit)
    for slot_id, pos, label in group:
        col.selectbox(label, opts[slot_id], key=f"slot_{slot_id}",
                      format_func=player_label, placeholder="Pick a player")

rink_spot.markdown(rink_svg(), unsafe_allow_html=True)

chosen = [st.session_state[f"slot_{s}"] for s, _, _ in SLOTS if st.session_state[f"slot_{s}"] is not None]
total = players.loc[chosen, "last7_points_per_game"].sum() if chosen else 0
st.markdown(
    f'<div class="lineup-total"><b>Lineup total:</b> '
    f'<span style="color:{colors["blue"]};font-weight:800">{total:.1f}</span> points per game '
    f'(last 7 days) &nbsp;·&nbsp; {len(chosen)} of {len(SLOTS)} spots filled</div>'
    f'<div class="lineup-note">Skaters only: the NHL data used here doesn\'t include goalies, '
    f'so there is no goalie spot. The lineup board shows every skater and ignores the sidebar filters.</div>',
    unsafe_allow_html=True,
)

# ---------- Shared helpers for the charts ----------
POS_NAME = {"C": "C", "L": "LW", "R": "RW", "D": "D"}


def style_chart(chart):
    """Give an Altair chart our colors so it matches light or dark mode."""
    return (chart.configure(background="transparent")
                 .configure_axis(labelColor=colors["muted"], titleColor=colors["muted"],
                                 gridColor=colors["border"], domainColor=colors["border"],
                                 tickColor=colors["border"], labelFontSize=12, titleFontSize=12)
                 .configure_legend(labelColor=colors["text"], titleColor=colors["muted"])
                 .configure_view(strokeWidth=0))


def show_chart(chart):
    """Draw a chart full width with our styling (theme=None keeps our colors)."""
    st.altair_chart(style_chart(chart), use_container_width=True, theme=None)


def section(title, question):
    """Section title with the question it answers underneath."""
    st.header(title)
    st.markdown(f'<div class="section-q">{question}</div>', unsafe_allow_html=True)


def takeaway(how_to_read, result, accent):
    """A box under a chart: how to read it, and what the data says right now."""
    st.markdown(
        f'<div class="takeaway" style="--accent:{accent}">'
        f'<div><b>How to read this:</b> {how_to_read}</div>'
        f'<div><b>Takeaway:</b> {result}</div></div>',
        unsafe_allow_html=True)


def name_team(row):
    """'Player Name (TEAM)' for chart labels."""
    return f"{row['skater_name']} ({row['team']})"


# ---------- 1. Who's Hot ----------
section("Who's Hot", "Which skaters are scoring more (or less) than usual right now?")
if f.empty:
    st.info("No skaters match the filters.")
else:
    risers = f.nlargest(10, "ppg_change")
    fallers = f.nsmallest(10, "ppg_change")
    hc = pd.concat([risers, fallers]).drop_duplicates("player_id").copy()
    hc["player"] = hc.apply(name_team, axis=1)
    hc["trend"] = hc["ppg_change"].apply(lambda x: "Heating up" if x >= 0 else "Cooling off")
    hc["pos"] = hc["position"].map(POS_NAME)

    bars = alt.Chart(hc).mark_bar(cornerRadius=3).encode(
        x=alt.X("ppg_change:Q", title="Change in points per game (last 7 days vs. season)"),
        y=alt.Y("player:N", sort="-x", title=None),
        color=alt.Color("trend:N", title=None,
                        scale=alt.Scale(domain=["Heating up", "Cooling off"],
                                        range=[colors["hot"], colors["cold"]])),
        tooltip=[alt.Tooltip("player:N", title="Skater"), alt.Tooltip("pos:N", title="Position"),
                 alt.Tooltip("last7_points_per_game:Q", title="Last 7 days PPG", format=".2f"),
                 alt.Tooltip("season_points_per_game:Q", title="Season PPG", format=".2f"),
                 alt.Tooltip("ppg_change:Q", title="Change", format="+.2f")],
    ).properties(height=max(300, 26 * len(hc)))
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=colors["muted"]).encode(x="x:Q")
    show_chart(bars + zero)

    top, low = risers.iloc[0], fallers.iloc[0]
    takeaway(
        "Each bar compares a skater's points per game over the last 7 days with their season "
        "average. Red bars to the right are scoring <b>more</b> than usual; blue bars to the left "
        "are scoring <b>less</b>. Hover a bar for the numbers.",
        f"<b>{html.escape(top['skater_name'])}</b> is the hottest skater "
        f"({signed(top['ppg_change'], 2)} points per game) and is a strong start. "
        f"<b>{html.escape(low['skater_name'])}</b> is cooling off the most "
        f"({signed(low['ppg_change'], 2)}), so consider benching. Seven days is a small "
        "sample, so check how many games they played in the table below.",
        colors["hot"])

    with st.expander("See every skater"):
        table = f.sort_values("ppg_change", ascending=False).copy()
        table["Form"] = table["form"].map({"hot": "Hot", "cold": "Cold"}).fillna("Steady")
        table["Pos"] = table["position"].map(POS_NAME)
        table = table.rename(columns={
            "skater_name": "Skater", "team": "Team", "last7_games": "Games (7 days)",
            "last7_points_per_game": "Last 7 days PPG", "season_points_per_game": "Season PPG",
            "ppg_change": "Change"})
        st.dataframe(
            table[["Skater", "Team", "Pos", "Form", "Games (7 days)",
                   "Last 7 days PPG", "Season PPG", "Change"]],
            hide_index=True, use_container_width=True,
            column_config={c: st.column_config.NumberColumn(format="%.2f")
                           for c in ["Last 7 days PPG", "Season PPG", "Change"]})


# ---------- 2. Best Matchups ----------
section("Best Matchups", "Which teams give up the most points to each position?")
if m.empty:
    st.info("No matchup data for these filters.")
else:
    team_games = opp_pos.groupby("opponent")["game_date"].nunique().rename("games")
    heat = (m.groupby(["opponent", "position"])["points_allowed"].sum()
              .reset_index().join(team_games, on="opponent"))
    heat["per_game"] = heat["points_allowed"] / heat["games"]
    heat["pos"] = heat["position"].map(POS_NAME)
    order = heat.groupby("opponent")["per_game"].sum().sort_values(ascending=False).index.tolist()
    pos_order = [POS_NAME[p] for p in ["C", "L", "R", "D"] if p in heat["position"].unique()]

    low_color = "#FFF4E5" if not dark else colors["card"]
    base = alt.Chart(heat).encode(
        x=alt.X("pos:N", sort=pos_order, title="Position", axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("opponent:N", sort=order, title="Opponent"),
    )
    cells = base.mark_rect(cornerRadius=3).encode(
        color=alt.Color("per_game:Q", title="Points allowed per game",
                        scale=alt.Scale(range=[low_color, colors["hot"]])),
        tooltip=[alt.Tooltip("opponent:N", title="Opponent"), alt.Tooltip("pos:N", title="Position"),
                 alt.Tooltip("per_game:Q", title="Points allowed per game", format=".2f"),
                 alt.Tooltip("games:Q", title="Games")],
    )
    labels = base.mark_text(fontSize=11, color=colors["text"]).encode(text=alt.Text("per_game:Q", format=".1f"))
    show_chart((cells + labels).properties(height=22 * len(order)))

    best = {POS_NAME[p]: g.loc[g["per_game"].idxmax(), "opponent"]
            for p, g in heat.groupby("position")}
    best_text = ", ".join(f"<b>{pos}</b> vs. <b>{team}</b>" for pos, team in best.items())
    takeaway(
        "Each square shows how many points a team gives up per game to one position. "
        "Darker red means an easier matchup. The softest defenses are at the top.",
        f"<b>{order[0]}</b> is the easiest team to score against overall. Best matchup for each "
        f"position: {best_text}. When your player faces one of these teams, lean toward starting them.",
        colors["gold"])


# ---------- 3. Rising Ice Time ----------
section("Rising Ice Time", "Who is getting more minutes, and do their points follow?")
recent_f = f[f["last7_games"] > 0].copy()
if recent_f.empty:
    st.info("No recent games for these filters.")
else:
    recent_f["toi_change"] = recent_f["last7_avg_toi_min"] - recent_f["season_avg_toi_min"]
    movers = recent_f.nlargest(10, "toi_change").copy()
    movers["player"] = movers.apply(name_team, axis=1)
    order = movers["player"].tolist()

    base = alt.Chart(movers).encode(y=alt.Y("player:N", sort=order, title=None))
    rule = base.mark_rule(color=colors["border"], strokeWidth=3).encode(
        x=alt.X("season_avg_toi_min:Q", title="Minutes per game", scale=alt.Scale(zero=False)),
        x2="last7_avg_toi_min:Q")
    tips = [alt.Tooltip("player:N", title="Skater"),
            alt.Tooltip("season_avg_toi_min:Q", title="Season minutes", format=".1f"),
            alt.Tooltip("last7_avg_toi_min:Q", title="Last 7 days minutes", format=".1f"),
            alt.Tooltip("toi_change:Q", title="Change", format="+.1f")]
    season_dot = base.mark_circle(size=110, color=colors["muted"], opacity=1).encode(
        x="season_avg_toi_min:Q", tooltip=tips)
    recent_dot = base.mark_circle(size=150, color=colors["blue"], opacity=1).encode(
        x="last7_avg_toi_min:Q", tooltip=tips)
    show_chart((rule + season_dot + recent_dot).properties(height=max(260, 32 * len(movers))))

    up = movers.iloc[0]
    takeaway(
        "The gray dot is a skater's season average minutes; the blue dot is the last 7 days. "
        "A long line means a big jump in ice time. More minutes usually means more chances to score.",
        f"<b>{html.escape(up['skater_name'])}</b> has the biggest jump "
        f"({signed(up['toi_change'])} minutes per game). Skaters on this list are good "
        "pickup or start options, even before their points catch up.",
        colors["blue"])

    # Player trend: ice time and points game by game
    st.subheader("Player trend")
    pick_ids = recent_f.sort_values("toi_change", ascending=False)["player_id"].tolist()
    names = recent_f.set_index("player_id").apply(name_team, axis=1)
    pid = st.selectbox("Pick a skater", pick_ids, format_func=lambda i: names[i], key="trend_player")
    pg = games[games["player_id"] == pid].sort_values("game_date")

    xenc = alt.X("game_date:N", title="Game date", axis=alt.Axis(labelAngle=-45))
    pts = alt.Chart(pg).mark_bar(color=colors["gold"], opacity=0.85, cornerRadius=3).encode(
        x=xenc, y=alt.Y("points:Q", title="Points", axis=alt.Axis(tickMinStep=1, titleColor=colors["gold"])),
        tooltip=[alt.Tooltip("game_date:N", title="Date"), alt.Tooltip("opponent:N", title="Opponent"),
                 alt.Tooltip("points:Q", title="Points"), alt.Tooltip("toi_min:Q", title="Minutes", format=".1f")])
    toi = alt.Chart(pg).mark_line(color=colors["blue"], point=True, strokeWidth=3).encode(
        x=xenc, y=alt.Y("toi_min:Q", title="Minutes on ice", scale=alt.Scale(zero=False),
                        axis=alt.Axis(titleColor=colors["blue"])))
    show_chart(alt.layer(pts, toi).resolve_scale(y="independent").properties(height=320))

    avg_toi = pg["toi_min"].mean()
    more, less = pg[pg["toi_min"] >= avg_toi], pg[pg["toi_min"] < avg_toi]
    if len(more) and len(less):
        result = (f"In games with above-average minutes, <b>{html.escape(pg['skater_name'].iloc[0])}</b> "
                  f"scored <b>{more['points'].mean():.2f}</b> points per game, vs. "
                  f"<b>{less['points'].mean():.2f}</b> in games with fewer minutes.")
    else:
        result = "Not enough games yet to compare high- and low-minute games."
    takeaway("Gold bars are points in each game (left scale); the blue line is minutes on ice "
             "(right scale). If the bars rise when the line rises, more ice time is turning into points.",
             result, colors["gold"])


# ---------- 4. Compare Players ----------
section("Compare Players", "Stuck between two skaters? See who has the edge.")
everyone = form.sort_values("last7_points_per_game", ascending=False)
ids = everyone["player_id"].tolist()
labels_all = everyone.set_index("player_id").apply(name_team, axis=1)
if len(ids) < 2:
    st.info("Not enough skaters to compare yet.")
else:
    a_col, b_col = st.columns(2)
    a_id = a_col.selectbox("Player A", ids, index=0, format_func=lambda i: labels_all[i], key="cmp_a")
    b_id = b_col.selectbox("Player B", ids, index=1, format_func=lambda i: labels_all[i], key="cmp_b")
    a, b = form.set_index("player_id").loc[a_id], form.set_index("player_id").loc[b_id]

    # (label, value for a, value for b, number format, higher is better?)
    rows = [
        ("Points per game, last 7 days", a["last7_points_per_game"], b["last7_points_per_game"], "{:.2f}", True),
        ("Points per game, season", a["season_points_per_game"], b["season_points_per_game"], "{:.2f}", True),
        ("Minutes per game, last 7 days", a["last7_avg_toi_min"], b["last7_avg_toi_min"], "{:.1f}", True),
        ("Minutes per game, season", a["season_avg_toi_min"], b["season_avg_toi_min"], "{:.1f}", True),
        ("Power-play points, last 7 days", a["last7_pp_points"], b["last7_pp_points"], "{:.0f}", True),
        ("Shots per game, season", a["season_shots"] / a["season_games"],
         b["season_shots"] / b["season_games"], "{:.1f}", True),
        ("Games, last 7 days", a["last7_games"], b["last7_games"], "{:.0f}", True),
    ]
    def photo(row, pid):
        """Round headshot shown above a player's name in the comparison table."""
        return (f'<img src="{headshot_url(row["team"], pid)}" alt="" '
                f'style="width:72px;height:72px;border-radius:50%;object-fit:cover;'
                f'background:#E5E7EB;display:block;margin:0 auto 0.4rem auto;">')

    a_wins = b_wins = 0
    body = ""
    for label, va, vb, fmt, higher in rows:
        a_better = va > vb if higher else va < vb
        b_better = vb > va if higher else vb < va
        a_wins += a_better
        b_wins += b_better
        sa = f'color:{colors["blue"]};font-weight:800' if a_better else ""
        sb = f'color:{colors["blue"]};font-weight:800' if b_better else ""
        body += (f'<tr><td style="{sa}">{fmt.format(va)}</td><td class="metric">{label}</td>'
                 f'<td style="{sb}">{fmt.format(vb)}</td></tr>')
    badge = {"hot": "Hot", "cold": "Cold"}
    body += (f'<tr><td>{badge.get(a["form"], "Steady")}</td><td class="metric">Form</td>'
             f'<td>{badge.get(b["form"], "Steady")}</td></tr>')
    st.markdown(
        f'<table class="compare-table"><tr><th>{photo(a, a_id)}{html.escape(a["skater_name"])}</th><th></th>'
        f'<th>{photo(b, b_id)}{html.escape(b["skater_name"])}</th></tr>{body}</table>',
        unsafe_allow_html=True)

    if a_id == b_id:
        result = "Pick two different skaters to compare."
    elif a_wins == b_wins:
        result = "It's a toss-up. Check the Best Matchups heatmap and start whoever has the easier opponent."
    else:
        win, lose = (a, b) if a_wins > b_wins else (b, a)
        result = (f"<b>{html.escape(win['skater_name'])}</b> wins {max(a_wins, b_wins)} of {len(rows)} "
                  f"categories, so lean toward starting them over {html.escape(lose['skater_name'])}.")
    takeaway("The better number in each row is highlighted in blue. Recent stats (last 7 days) "
             "show current form; season stats show what to expect over time.",
             result, colors["blue"])
