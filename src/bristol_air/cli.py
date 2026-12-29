import argparse
import logging
from pathlib import Path

from bristol_air import live, load


def main() -> None:
    parser = argparse.ArgumentParser(prog="bristol-air", description="Load air quality readings")
    commands = parser.add_subparsers(dest="command", required=True)
    csv_command = commands.add_parser("load-csv", help="load the council's history file")
    csv_command.add_argument("path", type=Path)
    csv_command.add_argument(
        "--force", action="store_true", help="load even if this exact file was loaded before"
    )
    commands.add_parser("load-live", help="load the latest readings from the council's API")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    with load.connect() as conn:
        load.init_db(conn)
        if args.command == "load-csv":
            load.load_csv(conn, args.path, force=args.force)
        else:
            load.load_records(conn, live.fetch_latest(), source_name=live.SERVICE_URL)
