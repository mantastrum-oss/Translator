import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import bot


def _fake_supabase(tables: dict[str, list[dict]], max_rows: int = 1000):
    """Acts like PostgREST: honours order/limit/offset and never returns more than max_rows."""
    calls = []

    def request(method, table, payload=None, query=""):
        calls.append((table, query))
        params = {k: v[0] for k, v in parse_qs(query.lstrip("?")).items()}
        column = params["order"].split(".")[0]
        rows = sorted(tables.get(table, []), key=lambda r: r[column])
        offset = int(params.get("offset", 0))
        limit = min(int(params.get("limit", max_rows)), max_rows)
        return rows[offset:offset + limit]

    return request, calls


class SupabaseStateLoadTests(unittest.TestCase):
    def test_loads_every_user_language_past_the_1000_row_limit(self):
        users = [{"user_id": str(10_000 + i), "language_code": "LT" if i == 1813 else "EN-GB"} for i in range(1814)]
        request, calls = _fake_supabase({"user_languages": users})
        with patch.object(bot, "supabase_request", side_effect=request):
            state = bot.load_supabase_state()
        self.assertEqual(len(state["user_languages"]), 1814)
        self.assertEqual(state["user_languages"][11_813], "LT")
        self.assertEqual(sum(1 for table, _ in calls if table == "user_languages"), 3)  # 1000 + 814 + empty

    def test_server_page_smaller_than_requested_still_reads_everything(self):
        users = [{"user_id": str(i), "language_code": "DE"} for i in range(1, 251)]
        request, _ = _fake_supabase({"user_languages": users}, max_rows=100)
        with patch.object(bot, "supabase_request", side_effect=request):
            state = bot.load_supabase_state()
        self.assertEqual(len(state["user_languages"]), 250)

    def test_loads_guild_and_channel_settings(self):
        request, _ = _fake_supabase({
            "guild_settings": [{"guild_id": "1", "translate_buttons_enabled": False}],
            "channel_overrides": [{"channel_id": "2", "translate_buttons_enabled": True}],
        })
        with patch.object(bot, "supabase_request", side_effect=request):
            state = bot.load_supabase_state()
        self.assertEqual(state["user_languages"], {})
        self.assertEqual(state["settings"]["guild_settings"], {"1": False})
        self.assertEqual(state["settings"]["channel_overrides"], {"2": True})


if __name__ == "__main__":
    unittest.main()
