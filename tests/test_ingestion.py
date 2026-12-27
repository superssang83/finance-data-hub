"""Ingestion tests against a local fake SKY server."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "sources" / "blackbaud"
sys.path.insert(0, str(SOURCE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fake_sky_server import FakeSkyServer, FakeSkyState
from raw_pages import COMPLETE_NAME, resume_run, start_run
import run_import


def _account(account_id: int, marker: str) -> dict:
    return {
        "account_id": account_id,
        "account_number": f"01-{account_id:04d}",
        "description": marker,
        "prevent_data_entry": False,
    }


def _batch(batch_id: int, marker: str) -> dict:
    return {
        "batch_id": batch_id,
        "ui_batch_id": str(batch_id),
        "description": marker,
        "batch_status": "Posted",
        "date_modified": "2026-01-01T00:00:00",
    }


def _line(entry_id: int, marker: str) -> dict:
    return {
        "journal_entry_id": entry_id,
        "account_number": "01-0001",
        "line_number": entry_id,
        "type_code": "Debit",
        "amount": 1,
        "post_date": "2026-01-01T00:00:00",
        "reference": marker,
        "distributions": [],
    }


class IngestionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.state = FakeSkyState()
        self.server = FakeSkyServer(self.state)
        self.server.start()
        self.temp = tempfile.TemporaryDirectory()
        self.raw_base = Path(self.temp.name) / "raw" / "blackbaud"
        self.raw_base.mkdir(parents=True)
        self.env = {
            "BLACKBAUD_API_BASE": self.server.base_url,
            "BLACKBAUD_RAW_BASE": str(self.raw_base),
        }

    def tearDown(self) -> None:
        self.server.stop()
        self.temp.cleanup()

    def load_fixture(self, marker: str, account_count: int = 3) -> None:
        self.state.marker = marker
        self.state.accounts = [_account(index, marker) for index in range(1, account_count + 1)]
        self.state.batches = [_batch(10, marker), _batch(11, marker)]
        self.state.lines_by_batch = {
            10: [_line(100, marker), _line(101, marker)],
            11: [],
        }

    def run_import(self, resume: bool = False) -> None:
        argv = ["run_import.py"]
        if resume:
            argv.append("--resume")
        session = {
            "access_token": "test-token",
            "environment_name": "SKY Developer Cohort Environment 1",
            "legal_entity_name": "Sandbox",
        }
        with patch.dict(os.environ, self.env, clear=False):
            with patch.object(run_import, "login", return_value=session):
                with patch.object(
                    run_import,
                    "load_env",
                    return_value={"BLACKBAUD_SUBSCRIPTION_KEY": "test-key"},
                ):
                    with patch.object(run_import, "find_env_file", return_value=Path("/dev/null")):
                        with patch.object(sys, "argv", argv):
                            run_import.RAW_BASE = Path(self.env["BLACKBAUD_RAW_BASE"])
                            run_import.main()

    def latest_run(self) -> Path:
        runs = sorted(
            path for path in self.raw_base.iterdir() if path.name.startswith("run-")
        )
        self.assertTrue(runs)
        return runs[-1]

    def test_count_pagination_fetches_a_short_page_when_count_is_not_reached(self) -> None:
        self.load_fixture("short-page", account_count=3)
        self.state.page_size = 2
        self.run_import()
        run_dir = self.latest_run()
        first = json.loads((run_dir / "accounts" / "offset-0000.json").read_text())
        second = json.loads((run_dir / "accounts" / "offset-0002.json").read_text())
        self.assertEqual(len(first["value"]), 2)
        self.assertEqual(len(second["value"]), 1)
        self.assertTrue((run_dir / COMPLETE_NAME).is_file())

    def test_full_last_page_stops_when_count_is_reached(self) -> None:
        self.load_fixture("full-page", account_count=500)
        self.run_import()
        run_dir = self.latest_run()
        account_offsets = [
            path for path in self.state.requests if path.startswith("/accounts?")
        ]
        self.assertEqual(len(account_offsets), 1)
        self.assertTrue((run_dir / COMPLETE_NAME).is_file())
        self.assertFalse((run_dir / "accounts" / "offset-0500.json").exists())

    def test_empty_page_before_count_raises(self) -> None:
        self.load_fixture("empty-page", account_count=3)
        self.state.empty_accounts_before_count = True
        self.state.page_size = 2
        with self.assertRaises(RuntimeError):
            self.run_import()
        run_dir = self.latest_run()
        self.assertFalse((run_dir / COMPLETE_NAME).exists())

    def test_zero_count_batch_is_valid(self) -> None:
        self.load_fixture("zero-batch")
        self.run_import()
        run_dir = self.latest_run()
        empty_batch = json.loads(
            (run_dir / "journalentrybatches" / "11" / "journalentries-offset-0000.json").read_text()
        )
        self.assertEqual(empty_batch["count"], 0)
        self.assertEqual(empty_batch["value"], [])
        self.assertTrue((run_dir / COMPLETE_NAME).is_file())

    def test_resume_does_not_mix_completed_and_interrupted_runs(self) -> None:
        legacy = self.raw_base / "accounts"
        legacy.mkdir()
        (legacy / "offset-0000.json").write_text('{"count":1,"value":[{"legacy":true}]}')

        self.load_fixture("run-one", account_count=3)
        self.run_import()
        first_run = self.latest_run()
        self.assertTrue((first_run / COMPLETE_NAME).is_file())
        first_account = json.loads((first_run / "accounts" / "offset-0000.json").read_text())
        self.assertEqual(first_account["value"][0]["description"], "run-one")

        self.load_fixture("run-two", account_count=3)
        self.state.reset_requests()
        self.state.fail_after = 1
        with self.assertRaises(Exception):
            self.run_import()
        second_run = self.latest_run()
        self.assertNotEqual(first_run, second_run)
        self.assertFalse((second_run / COMPLETE_NAME).exists())

        self.state.fail_after = None
        self.state.reset_requests()
        self.run_import(resume=True)
        self.assertTrue((second_run / COMPLETE_NAME).is_file())

        resumed_account = json.loads((second_run / "accounts" / "offset-0000.json").read_text())
        self.assertEqual(resumed_account["value"][0]["description"], "run-two")
        unchanged_first = json.loads((first_run / "accounts" / "offset-0000.json").read_text())
        self.assertEqual(unchanged_first["value"][0]["description"], "run-one")
        self.assertEqual(
            json.loads((legacy / "offset-0000.json").read_text())["value"][0]["legacy"],
            True,
        )
        self.assertFalse(any("/accounts?" in path for path in self.state.requests))

    def test_resume_after_complete_raises(self) -> None:
        self.load_fixture("complete")
        self.run_import()
        with self.assertRaises(RuntimeError):
            resume_run(self.raw_base)

    def test_new_run_folder_does_not_reuse_legacy_paths(self) -> None:
        run_dir = start_run(self.raw_base)
        self.assertTrue(run_dir.name.startswith("run-"))
        self.assertNotEqual(run_dir.name, "accounts")


if __name__ == "__main__":
    unittest.main()
