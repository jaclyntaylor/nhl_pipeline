# nhl_medallion_pipeline

A Medallion (Bronze -> Silver -> Gold) data pipeline in plain Python, reading the NHL Stats API, which is comprised of skater game logs, into an Azure Data Lake (ADLS Gen2), before ending in a dashboard to display the data into a meaningful format for analysis. 

**Live dashboard:** https://fantasyhockeythelineuplab.streamlit.app/

## Stakeholder
A fantasy hockey manager deciding which skaters to start or pick up each week. The dashboard answers:

1. **Who's Hot:** Which skaters are hot or cold: points per game over the last 7 days compared with their season average?
2. **Best Matchups:** Which teams give up the most points to each position (C / LW / RW / D)?
3. **Rising Ice Time:** Whose ice time is going up, and do their points move with it?

## Data source
##link to nhl api
`https://api.nhle.com/stats/rest/en/skater/summary?isAggregate=false&isGame=true`

* One row per skater per game, with around 30 fields (goals, assists, shots, ice time, power-play points, faceoff %, team, opponent, position, game date)
### this also means one skater can/will have several rows total if they play in multiple games.
  
* Filtered with `cayenneExp=gameDate>="YYYY-MM-DD"`; results come in pages of 100 (`start`, `limit`, sorted by `gameId`, `playerId`)

**Why paging instead of `limit=-1`:** Without a limit, the API caps each response at 50 rows, and the instructor's approval asked for `limit=-1` to get every row in one call. We page through the results 100 rows at a time instead, which also returns every row. Each run logs the rows received and the API's `total`, so any missing rows would show up in the log.

**Watermark:** The API filters on `gameDate`, a date rather than a timestamp. Each Bronze run asks for every game on or after (watermark date - 1 day). The one-day overlap catches late-finishing games and stat corrections. Silver removes the resulting duplicates on (`game_id`, `player_id`), keeping the newest `load_ts`. The next one covers a missed run because its window starts from the last successful watermark.

## Describing what each layer does

### Bronze (`bronze.py`)
# getting the original data pulled in for the project
* Reads: The NHL Stats API, every skater-game row since the watermark date minus one day (all pages)
* Writes: `bronze/nhl/load_date=YYYY-MM-DD/load_hr=HH/skater_games_HHMMSS.jsonl` (raw JSON, one stat line per line, plus `load_ts`)
* Partitioned by: load time
* Strategy: append only, watermark `nhl_to_bronze`

### Silver (`silver.py`)
### cleaning/transforming the data to make the gold layer possible to use for further projects
* Reads: new Bronze partitions and starts the data cleaning/transforming process
* Writes: `silver/skater_games/game_date=YYYY-MM-DD/part-0.parquet` (renamed to snake_case, typed, deduped)
* Partitioned by: game date (the API has no game start time, so there is no hour level)
* Strategy: overwrite touched partitions, newest `load_ts` wins per (`game_id`, `player_id`), watermark `bronze_to_silver`
* Derived columns: `toi_min`, `points_per_60`, `shots_per_60`, `position_group` (F / D), `is_home`, `game_dow`

### Gold (`gold.py`)
### gives a better final dataset to be useful for the dashboard
* Reads: Silver, last 3 days (every Silver day on the very first run, to backfill)
* Writes: `gold/<table>/game_date=YYYY-MM-DD/part-0.parquet` plus `gold/tableau/<table>.csv`
* The `tableau` folder name is left over from our first plan to use Tableau. The Streamlit dashboard reads the CSVs from this folder.
* Partitioned by: game date
* Strategy: rebuild the last 3 days every run, no watermark

Gold tables:

| Table | One row per | Answers |
|---|---|---|
| `skater_games` | skater per game | player detail view |
| `team_daily` | team per game day | Q3: team scoring, power-play and ice-time trends |
| `opponent_vs_position` | opponent x position x day | Q2: matchups |
| `player_form` | player (snapshot, not partitioned) | Q1: last 7 days vs. season, labeled hot / steady / cold |

`player_form` needs the whole season, so it is rebuilt every run from all of `gold/skater_games`. Silver is still only read for the last 3 days.

## Files
### the files/scripts needed for the different layers and functions of the project. We decided to split this into several scripts for clarity and to be able to see where a setp could possibly breakdown(easier debugging)
```
pipeline/
  config.py          all settings, split into GENERIC / BRONZE / SILVER / GOLD sections
  utils.py           generic helpers: logger, lake connection, watermarks, read/write files, run wrapper
  bronze_utils.py    functions used only by Bronze: watermark -> paged API call -> write file
  silver_utils.py    functions used only by Silver: read new Bronze, rename/type, dedupe, derived columns
  gold_utils.py      functions used only by Gold: one build_* function per table, CSV export
  bronze.py          entry point, step by step
  silver.py          entry point, step by step
  gold.py            entry point, step by step
dashboard/
  app.py             the Streamlit dashboard (reads only the Gold CSVs)
  requirements.txt   packages for the dashboard (streamlit, pandas, adlfs)
requirements.txt
.env.example         template for pipeline/.env (storage account name and key)
```

## Run it on your laptop
### on your own terminal, running the pipeline
1. In the Azure portal create a Storage Account with hierarchical namespace enabled and four containers: `bronze`, `silver`, `gold`, `meta`.
2. Copy `.env.example` to `pipeline/.env` and fill in the account name and an access key.
3. Install and run:

```
pip install -r requirements.txt
cd pipeline
python bronze.py
python silver.py
python gold.py
```

The first Bronze run has no watermark, so it looks back 7 days. Run `bronze.py` a second time a minute later: the log shows a start time taken from the watermark instead of the 7-day lookback. Because of the one-day overlap, the second run returns roughly the same rows again (yesterday's and today's games). That is expected, and Silver removes the duplicates. Run `silver.py` again and it should report only the new lines.

## Run it on Airflow
### on a virtual machine to not bog down your PC locally and use airflow dags to schedule run to not have to pay to run it constantly when that is unnecessary 
Each layer has its own DAG in the `airflow-dags` repo. Each DAG creates a VM, runs `pip install -r requirements.txt && cd pipeline && python <layer>.py`, deletes the VM, and triggers the next layer's DAG. Bronze runs every 2 hours; Silver and Gold run only when triggered. The VM gets `STORAGE_ACCOUNT` and `STORAGE_KEY` as environment variables from the DAG.

NHL games are mostly played in the evening (North American time), so new stat lines arrive in a nightly burst. Daytime runs mostly re-pull the overlap day.

## Dashboard
### the final step: turning the Gold tables into something a fantasy manager can use
**Live link:** https://fantasyhockeythelineuplab.streamlit.app/

Built with Streamlit. It reads **only** the Gold CSVs in `gold/tableau/`, straight from the storage account, and refreshes every 10 minutes.

What's on it:
* **KPI cards:** hottest skater, softest matchup, biggest ice-time jump, and how many skaters are hot vs. cold
* **Build Your Lineup:** a hockey rink with 2 forward lines and 2 defense pairs. Pick a player for each spot (or use Auto-fill), and each spot shows the player's photo, form, and recent points per game. There is no goalie spot because the data only has skaters.
* **Who's Hot (Q1):** the 10 skaters heating up the most and the 10 cooling off the most, plus a full table
* **Best Matchups (Q2):** a heatmap of points allowed per game by each team to each position
* **Rising Ice Time (Q3):** the biggest ice-time risers, plus a game-by-game chart of one player's minutes and points
* **Compare Players:** two skaters side by side to help with start/sit decisions
* Each chart has a short "How to read this" and "Takeaway" box, filters for Team and Position, and a light/dark mode switch.

Player photos come from the NHL's public headshot site, using each player's ID and team.

### Run the dashboard on your laptop
1. Create `dashboard/.streamlit/secrets.toml` with the same account name and key as `pipeline/.env`:
```
STORAGE_ACCOUNT = "your-storage-account-name"
STORAGE_KEY = "your-storage-key"
```
This file is in `.gitignore`, so the key never goes to GitHub.

2. Install and run:
```
cd dashboard
pip install -r requirements.txt
streamlit run app.py
```

### Deploy (Streamlit Community Cloud)
The live app is hosted for free on Streamlit Community Cloud from GitHub, with `dashboard/app.py` as the main file. The storage account name and key are saved in the app's **Secrets** settings on Streamlit, not in the code. Every push to GitHub updates the live app.

## How failures are handled
### easier ability to spot issues and fix them quicker to not affect the later step as bad and cause issues in the project when it trickles down to the dashboard
* Every entry point ends with `utils.run(main, "<layer>")`. On any error it prints the full traceback to the console (which Airflow shows in the task log UI) and exits non-zero, so Airflow marks the task failed and retries it.
* Each API page is tried up to 3 times before the run fails, because the NHL API is unofficial and occasionally times out.
* A watermark is only written after the data write succeeds. A failed run therefore re-reads exactly the same window on retry, and a missed run is backfilled by the next one.
* Days with no games (off nights, All-Star break) produce no Silver or Gold partitions; the pipeline skips them instead of failing.
