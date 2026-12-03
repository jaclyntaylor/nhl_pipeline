"""
app.py
Streamlit dashboard for the NHL pipeline. Reads ONLY the Gold CSVs
(gold/tableau/*.csv) from the Azure storage account.

Run it:  streamlit run app.py   (from inside the dashboard/ folder)
"""

import pandas as pd
import streamlit as st
from adlfs import AzureBlobFileSystem

GOLD_CSV_FOLDER = "gold/tableau"      # where gold.py writes the CSVs

st.set_page_config(page_title="NHL Fantasy Dashboard", layout="wide")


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


form = load_table("player_form")
team_daily = load_table("team_daily")
opp_pos = load_table("opponent_vs_position")

st.title("NHL Fantasy Hockey Dashboard")
st.caption(f"Data through {form['as_of_date'].max()}")

# ---------- Filter (sidebar) ----------
teams = sorted(team_daily["team"].unique())
team_pick = st.sidebar.multiselect("Team", teams)

# ---------- KPIs ----------
c1, c2, c3 = st.columns(3)
c1.metric("Skaters tracked", len(form))
c2.metric("Hot players", int((form["form"] == "hot").sum()))
c3.metric("Cold players", int((form["form"] == "cold").sum()))

# ---------- Q1: Who is hot or cold? ----------
st.header("Q1: Hot and cold skaters (last 7 days vs. season)")
f = form if not team_pick else form[form["team"].isin(team_pick)]
st.dataframe(
    f.sort_values("ppg_change", ascending=False)[
        ["skater_name", "team", "position", "form",
         "last7_points_per_game", "season_points_per_game", "ppg_change"]
    ],
    hide_index=True,
)

# ---------- Q2: Which teams give up the most points to each position? ----------
st.header("Q2: Points allowed by opponent and position")
q2 = opp_pos.groupby(["opponent", "position"])["points_allowed"].sum().unstack(fill_value=0)
st.bar_chart(q2)

# ---------- Q3: Team trends over time ----------
st.header("Q3: Team points and power-play points over time")
t = team_daily if not team_pick else team_daily[team_daily["team"].isin(team_pick)]
q3 = t.groupby("game_date")[["points", "pp_points"]].sum()
st.line_chart(q3)
