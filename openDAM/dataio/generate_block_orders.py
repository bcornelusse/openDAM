import os
import sqlite3
from argparse import ArgumentParser

import numpy as np

from openDAM.dataio.create_dam_db_from_csv import insert_in_table, create_tables

BLOCK_ZONES = ("SICI", "SVIZ")
MIN_RATIO = 0.1
PERIODS = range(9, 21)
N_BLOCKS_PER_ZONE = 25
QUANTITY_RANGE = [1, 75]
MEAN_PRICE = 50
STDEV_PRICE = 10


def _lookup_zone_id(connection, day_id, zone_name):
    cursor = connection.cursor()
    cursor.execute(
        "SELECT ZONE_ID FROM ZONES WHERE DAY_ID = ? AND NAME = ?",
        (day_id, zone_name),
    )
    row = cursor.fetchone()
    if row is None:
        raise ValueError(f"Zone {zone_name!r} not found in ZONES table for day {day_id}")
    return int(row[0])


def populate_block_orders(connection, day_id):
    block_id = 0

    for zone in BLOCK_ZONES:
        zone_id = _lookup_zone_id(connection, day_id, zone)
        print(f"Creating blocks for zone {zone} (ZONE_ID={zone_id})")

        data = []
        profile_data = []

        for _block in range(1, N_BLOCKS_PER_ZONE + 1):
            block_id += 1
            price = float(np.random.normal(MEAN_PRICE, STDEV_PRICE))
            data.append([day_id, block_id, zone_id, price, MIN_RATIO])

            for period in range(1, 25):
                quantity = 0.0
                if period in PERIODS:
                    quantity = float(np.random.uniform(QUANTITY_RANGE[0], QUANTITY_RANGE[1]))
                profile_data.append([day_id, block_id, period, quantity])

        insert_in_table(connection, "BLOCKS", data)
        insert_in_table(connection, "BLOCK_DATA", profile_data)
        connection.commit()

        print(block_id)


def generate_blocks_for_db(db_path, from_date, to_date, seed=1984, create_tables_flag=False):
    """Populate random curtailable profile block orders in an existing SQLite database."""
    conn = sqlite3.connect(db_path)
    try:
        if create_tables_flag:
            create_tables(conn, ["BLOCKS", "BLOCK_DATA"])

        cursor = conn.cursor()
        cursor.execute("DELETE FROM BLOCKS")
        cursor.execute("DELETE FROM BLOCK_DATA")
        conn.commit()

        for date in range(int(from_date), int(to_date) + 1):
            np.random.seed(int(seed))
            populate_block_orders(conn, date)
    finally:
        conn.close()


if __name__ == "__main__":
    parser = ArgumentParser(
        description='Utility for Adding randomly generated blocks to a database. Block properties are defined at the top.')
    parser.add_argument("-p", "--path", help="Folder where data is located", required=True)
    parser.add_argument("-d", "--database",
                        help="Name of the sqlite database file, under the folder of the --path argument.", required=True)
    parser.add_argument("--from_date", help="Date of first day to import, as YYYYMMDD, cast as an int.",
                        required=True)
    parser.add_argument("--to_date", help="Date of last day to import, as YYYYMMDD, cast as an int.",
                        required=True)
    parser.add_argument("--create_tables", help="True if block related tables must be created", action="store_true", default=False)
    parser.add_argument("--seed", help="Seed for random number generation", default=1984)

    args = parser.parse_args()
    db_path = os.path.join(args.path, args.database)
    generate_blocks_for_db(
        db_path,
        from_date=args.from_date,
        to_date=args.to_date,
        seed=int(args.seed),
        create_tables_flag=args.create_tables,
    )
