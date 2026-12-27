"""Connect to the canonical PostgreSQL database."""

import os

import psycopg

DSN = os.environ.get("DATABASE_URL", "dbname=finance_data_hub")


def connect():
    return psycopg.connect(DSN)


def main() -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_user")
            database_name, user_name = cur.fetchone()
            print(database_name)
            print(user_name)


if __name__ == "__main__":
    main()