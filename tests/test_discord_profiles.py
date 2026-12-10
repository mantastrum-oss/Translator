import io
import sys
import urllib.error
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import bot


def _user(name="alice", global_name="Alice", avatar_key="abc", user_id=123, is_bot=False):
    avatar = SimpleNamespace(key=avatar_key) if avatar_key else None
    return SimpleNamespace(id=user_id, name=name, global_name=global_name, avatar=avatar, bot=is_bot)


class DiscordProfileTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bot.discord_profiles_saved.clear()
        self.storage = patch.object(bot, "supabase_is_storage", return_value=True)
        self.storage.start()

    def tearDown(self):
        self.storage.stop()
        bot.discord_profiles_saved.clear()

    def test_payload_has_public_profile_only(self):
        self.assertEqual(
            bot.discord_profile_payload(_user()),
            {"user_id": "123", "username": "alice", "display_name": "Alice", "avatar_hash": "abc"},
        )
        self.assertIsNone(bot.discord_profile_payload(_user(global_name=None, avatar_key=None))["avatar_hash"])

    async def test_saves_once_a_day_unless_the_profile_changes(self):
        with patch.object(bot, "save_discord_profile_to_supabase") as save:
            self.assertTrue(bot.remember_discord_profile(_user(), now_seconds=1000))
            self.assertFalse(bot.remember_discord_profile(_user(), now_seconds=2000))
            # Renamed: saved again at once.
            self.assertTrue(bot.remember_discord_profile(_user(global_name="Alicia"), now_seconds=3000))
            # Same profile a day later: saved again, so updated_at tracks last use.
            self.assertTrue(bot.remember_discord_profile(_user(global_name="Alicia"), now_seconds=3000 + 24 * 3600))
            await _drain()
        self.assertEqual(save.call_count, 3)
        self.assertEqual(save.call_args.args[0]["display_name"], "Alicia")

    async def test_failed_save_is_retried_next_time(self):
        with patch.object(bot, "save_discord_profile_to_supabase", side_effect=RuntimeError("down")):
            bot.remember_discord_profile(_user(), now_seconds=1000)
            await _drain()
        self.assertNotIn("123", bot.discord_profiles_saved)

    async def test_failed_save_logs_http_status_and_code_only(self):
        with patch.object(bot, "save_discord_profile_to_supabase", side_effect=_http_error(401, b'{"code":"PGRST301","message":"secret alice"}')), \
                patch.object(bot, "log") as log:
            bot.remember_discord_profile(_user(), now_seconds=1000)
            await _drain()
        log.assert_called_once_with("Profiles", "save failed: unauthorized http=401 code=PGRST301")

    def test_error_detail_handles_other_errors_and_odd_bodies(self):
        self.assertEqual(bot.supabase_error_detail(RuntimeError("down")), "")
        self.assertEqual(bot.supabase_error_detail(_http_error(503, b"<html>")), " http=503")
        self.assertEqual(bot.supabase_error_detail(_http_error(400, b'{"code":"bad code with spaces"}')), " http=400")
        self.assertEqual(bot.supabase_error_detail(_http_error(404, b"")), " http=404")

    def test_skips_bots_unknown_users_and_json_storage(self):
        self.assertFalse(bot.remember_discord_profile(_user(is_bot=True)))
        self.assertFalse(bot.remember_discord_profile(SimpleNamespace(id=5)))
        with patch.object(bot, "supabase_is_storage", return_value=False):
            self.assertFalse(bot.remember_discord_profile(_user()))

    def test_save_upserts_on_user_id(self):
        with patch.object(bot, "supabase_request") as request:
            bot.save_discord_profile_to_supabase({"user_id": "123", "username": "alice", "display_name": None, "avatar_hash": None})
        method, table, payload = request.call_args.args
        self.assertEqual((method, table), ("POST", "discord_profiles"))
        self.assertEqual(request.call_args.kwargs["query"], "?on_conflict=user_id")
        self.assertIn("updated_at", payload)

    def test_cleanup_deletes_profiles_unused_for_60_days(self):
        with patch.object(bot, "supabase_request") as request:
            bot.delete_stale_discord_profiles(now=datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc))
        request.assert_called_once_with("DELETE", "discord_profiles", query="?updated_at=lt.2026-10-11T12:00:00Z")

    async def test_translate_button_records_the_clicker(self):
        interaction = SimpleNamespace(user=_user(), message=None, channel=None, guild=None, locale="en-US")
        with patch.object(bot, "remember_discord_profile") as remember, \
             patch.object(bot, "check_translate_button_rate_limit", return_value=(False, 3)), \
             patch.object(bot, "send_response", new=AsyncMock()):
            await bot.TranslateButtonView().translate_button.callback(interaction)
        remember.assert_called_once_with(interaction.user)


def _http_error(status, body):
    return urllib.error.HTTPError("https://example.supabase.co/rest/v1/discord_profiles", status, "error", {}, io.BytesIO(body))


async def _drain():
    import asyncio

    for _ in range(5):
        await asyncio.sleep(0)
    await asyncio.sleep(0.05)


if __name__ == "__main__":
    unittest.main()
