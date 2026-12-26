"""Connect to the local canonical PostgreSQL database."""

import psycopg

DSN = "dbname=finance_data_hub"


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