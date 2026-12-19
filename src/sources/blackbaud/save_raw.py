"""Log in, then save account and journal-entry JSON through the project clients."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.chdir(ROOT)
sys.path.insert(0, str(Path(__file__).resolve().parent))

from accounts import save_accounts
from auth import find_env_file, load_env, login
from journal_entries import save_journal_entries


def main() -> None:
    session = login()
    subscription_key = load_env(find_env_file())["BLACKBAUD_SUBSCRIPTION_KEY"]
    token = session["access_token"]
    account_count = save_accounts(token, subscription_key)
    line_count = save_journal_entries(token, subscription_key, status="Posted")
    print(session["environment_name"])
    print("accounts", account_count)
    print("journal_lines", line_count)


if __name__ == "__main__":
    main()