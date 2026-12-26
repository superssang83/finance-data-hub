"""Log in, then save account and journal-entry JSON through the project clients."""

import os
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.chdir(ROOT)
sys.path.insert(0, str(Path(__file__).resolve().parent))

from accounts import save_accounts
from auth import find_env_file, load_env, login
from journal_entries import save_journal_entries
from raw_pages import QuotaExceeded, mark_complete, resume_run, start_run

RAW_BASE = Path(os.environ.get("BLACKBAUD_RAW_BASE", "raw/blackbaud"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Continue the latest unfinished import run",
    )
    args = parser.parse_args()
    session = login()
    subscription_key = load_env(find_env_file())["BLACKBAUD_SUBSCRIPTION_KEY"]
    token = session["access_token"]
    run_dir = resume_run(RAW_BASE) if args.resume else start_run(RAW_BASE)
    try:
        account_count = save_accounts(
            token, subscription_key, run_dir / "accounts", resume=args.resume
        )
        line_count = save_journal_entries(
            token,
            subscription_key,
            run_dir / "journalentrybatches",
            status="Posted",
            resume=args.resume,
        )
    except QuotaExceeded as exc:
        print(f"Blackbaud call quota exhausted: {exc}", file=sys.stderr)
        print("Saved pages are preserved. After the quota resets, rerun with --resume.", file=sys.stderr)
        sys.exit(1)
    mark_complete(run_dir)
    print(session["environment_name"])
    print("accounts", account_count)
    print("journal_lines", line_count)
    print("run", run_dir)


if __name__ == "__main__":
    main()
