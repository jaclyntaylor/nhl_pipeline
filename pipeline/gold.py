#adding main description of the code here
"""
gold.py  (Layer 3 of 3)

Build the tables Tableau reads, partitioned by game_date.

Gold has no watermark. Bronze re-pulls the previous day and the NHL can
correct stats after a game, so every run simply REBUILDS the last
GOLD_REBUILD_DAYS days from Silver and overwrites those day partitions.
Older days never change. player_form (season vs. last 7 days) is then
rebuilt from all of gold/skater_games.
"""
#adding in the necessary libraries and dependancies
import utils
import gold_utils

log = utils.get_logger("gold")

#adding in the main function
def main():
    fs = utils.get_fs()

    # which days to rebuild (all of Silver on the first run)
    days = gold_utils.days_to_rebuild(fs)             

    # read those days from Silver
    silver = gold_utils.read_silver(fs, days)         
    if silver.empty:
        log.info("No Silver data for these days. Gold done.")
        return

     # build + overwrite each game day
    for day, s in silver.groupby("game_date"):        
        gold_utils.write_day(fs, day, s)

    #season vs. recent form, from Gold
    gold_utils.build_player_form(fs)     

    #flat CSVs for Tableau
    gold_utils.export_csvs(fs)                         
    log.info("Gold done.")

#adding when to run
if __name__ == "__main__":
    utils.run(main, "gold")
