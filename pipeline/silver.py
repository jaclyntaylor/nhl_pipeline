#main decription of this script
"""
silver.py  (Layer 2 of 3)

Turn raw Bronze JSON into a clean, typed, deduplicated table of skater
stat lines (one row per player per game), partitioned by the date the
game was PLAYED. Touched partitions are overwritten.
"""
#importing libraries
import config
import utils
import silver_utils

log = utils.get_logger("silver")

#adding in the main function for the script for the silver layer
def main():
    fs = utils.get_fs()

    # what did we already process?
    watermark = silver_utils.get_watermark(fs)    

    # read only the new Bronze lines
    raw = silver_utils.read_new_bronze(fs, watermark)       
    if raw.empty:
        log.info("No new Bronze data. Silver done.")
        return

     # rename + type the columns
    df = silver_utils.flatten(raw) 

     #    newest version of each (game_id, player_id)
    df = silver_utils.dedupe(df)             

     #    partition key + derived columns
    df = silver_utils.add_columns(df)                      
    log.info("Cleaned to %d unique skater-game rows", len(df))


    # overwrite touched game_date partitions
    silver_utils.write_partitions(fs, df)                   

    newest = raw["load_ts"].max().to_pydatetime()
    utils.write_watermark(fs, config.SILVER_WATERMARK, newest)   # 5. only after step 4 worked
    log.info("Watermark moved to %s. Silver done.", newest)


if __name__ == "__main__":
    utils.run(main, "silver")
