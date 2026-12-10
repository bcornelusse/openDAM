import os
from argparse import ArgumentParser
import pandas
import sqlite3


TABLES = dict(
    BLOCKS='DAY_ID INTEGER, BLOCK_ID INTEGER, ZONE_ID INTEGER, PRICE NUMBER, MIN_RATIO NUMBER',
    BLOCK_DATA='DAY_ID INTEGER, BLOCK_ID INTEGER, PERIOD INTEGER, QUANTITY NUMBER',
    PUNORDERS='DAY_ID INTEGER, PUN_ID INTEGER, ZONE_ID INTEGER, PERIOD INTEGER, MERIT_ORDER INTEGER, VOLUME NUMBER, PRICE NUMBER',
    LINE_DATA='DAY_ID INTEGER, LINE_ID INTEGER, PERIOD INTEGER, CAPACITY_DOWN NUMBER, CAPACITY_UP NUMBER',
    LINES='DAY_ID INTEGER, LINE_ID INTEGER, ZONE_FROM INTEGER, ZONE_TO INTEGER',
    COMPLEXORDER_DATA='DAY_ID INTEGER, COMPLEX_ID INTEGER, PERIOD INTEGER, POSITION INTEGER, QUANTITY NUMBER, PRICE NUMBER',
    COMPLEXORDERS='DAY_ID INTEGER, COMPLEX_ID INTEGER, ZONE_ID INTEGER, TYPE TEXT, FIXED_TERM NUMBER, VARIABLE_TERM NUMBER, RAMP_UP NUMBER, RAMP_DOWN NUMBER, SCHEDULED_STOP_PERIODS INTEGER',
    CURVE_DATA='DAY_ID INTEGER, CURVE_ID INTEGER, POSITION INTEGER, QUANTITY NUMBER, PRICE NUMBER',
    CURVES='DAY_ID INTEGER, CURVE_ID INTEGER, ZONE_ID INTEGER, PERIOD INTEGER, TYPE TEXT',
    ZONES='DAY_ID INTEGER, ZONE_ID INTEGER, NAME TEXT, MINIMUMPRICE NUMBER, MAXIMUMPRICE NUMBER',
    DAYS='DAY_ID INTEGER, NPERIODS INTEGER')


def create_tables(conn, tables=None):
    """

    :param conn: a connection to the database.
    """
    curs = conn.cursor()


    for table in TABLES.keys() if not tables else tables:
        curs.execute("CREATE TABLE %s (%s);" % (table, TABLES[table]))


def _resolve_csv_path(path, table):
    lower_path = os.path.join(path, f"{table.lower()}.csv")
    if os.path.exists(lower_path):
        return lower_path
    return os.path.join(path, f"{table}.csv")


def load_csv_data(conn, path):
    """
    Create table content from input files in CSV format.

    :param conn: a connection to the database.
    :param path: path to the CSV file.
    """

    for table in TABLES.keys():
        print('Processing %s' % table)
        csv_path = _resolve_csv_path(path, table)
        df = pandas.read_csv(csv_path, index_col="DAY_ID", encoding="utf-8-sig")
        df.to_sql(table, conn, if_exists="append")

def insert_in_table(conn, table_name, data):
    cursor = conn.cursor()

    col_names = get_col_names(table_name)

    for row in data:
        cmd = "INSERT INTO %s (%s) values (%s)" % (table_name, ','.join(col_names), ', '.join('?'*len(col_names)))
        #print(cmd)
        cursor.execute(cmd, row)


def get_col_names(table_name):
    return [col.split(' ')[0] for col in TABLES[table_name].split(', ')]


def create_db_from_csv(path, db_name):
    """Create a SQLite database from CSV files in ``path``."""
    absolute_db_path = os.path.join(path, db_name)
    if os.path.exists(absolute_db_path):
        os.remove(absolute_db_path)
    conn = sqlite3.connect(absolute_db_path)
    try:
        create_tables(conn)
        load_csv_data(conn, path)
    finally:
        conn.close()
    return absolute_db_path


if __name__ == "__main__":
    parser = ArgumentParser(
        description='Utility for day-ahead electricity market clearing algorithm: store CSV files in DB')
    parser.add_argument("-p", "--path", help="Folder where data is located",
                        default='data')
    parser.add_argument("-d", "--database",
                        help="Name of the sqlite database file, under the folder of the --path argument.",
                        default='tests.sqlite3')

    args = parser.parse_args()
    create_db_from_csv(args.path, args.database)
    print("DONE")
