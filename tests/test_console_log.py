import logging
import unittest

import console_log
from console_log import (
    FAILURE_STYLE,
    GOOGLE_BLUE,
    GOOGLE_GREEN,
    GOOGLE_RED,
    GOOGLE_YELLOW,
    PROVIDER_STYLES,
    RESET,
    SUCCESS_STYLE,
    USER_STYLE,
    ConsoleFormatter,
    highlight_message,
)


def make_record(message: str, tag: str = "Button") -> logging.LogRecord:
    record = logging.LogRecord("bot", logging.INFO, __file__, 1, message, None, None)
    record.tag = tag
    return record


class HighlightMessageTests(unittest.TestCase):
    def test_usernames_are_bold_magenta(self):
        self.assertEqual(
            highlight_message("click by rafius97 target=en"),
            f"click by {USER_STYLE}rafius97{RESET} target=en",
        )
        self.assertEqual(
            highlight_message("invoked by prakis_ target=es"),
            f"invoked by {USER_STYLE}prakis_{RESET} target=es",
        )
        self.assertEqual(
            highlight_message("rate limited user kat_93 retry_after=3s"),
            f"rate limited user {USER_STYLE}kat_93{RESET} retry_after=3s",
        )

    def test_username_excludes_trailing_punctuation(self):
        self.assertEqual(
            highlight_message("All translation providers failed for user 123."),
            f"All translation providers {FAILURE_STYLE}failed{RESET} for user {USER_STYLE}123{RESET}.",
        )
        self.assertEqual(
            highlight_message("checkout failed for user 42: boom"),
            f"checkout {FAILURE_STYLE}failed{RESET} for user {USER_STYLE}42{RESET}: boom",
        )

    def test_dotted_username_kept_whole(self):
        self.assertIn(f"{USER_STYLE}some.name{RESET}", highlight_message("click by some.name target=en"))

    def test_madlad_and_outcomes(self):
        madlad = PROVIDER_STYLES["Madlad CTranslate2"]
        self.assertEqual(
            highlight_message("Madlad CTranslate2 succeeded."),
            f"{madlad}Madlad CTranslate2{RESET} {SUCCESS_STYLE}succeeded{RESET}.",
        )
        self.assertEqual(
            highlight_message("Madlad CTranslate2 provider failed: timeout"),
            f"{madlad}Madlad CTranslate2{RESET} provider {FAILURE_STYLE}failed{RESET}: timeout",
        )

    def test_google_letters_use_logo_colors(self):
        self.assertEqual(
            highlight_message("Attempting Provider: Google Cloud Translation"),
            "Attempting Provider: "
            f"{GOOGLE_BLUE}G{GOOGLE_RED}o{GOOGLE_YELLOW}o{GOOGLE_BLUE}g{GOOGLE_GREEN}l{GOOGLE_RED}e{RESET}"
            " Cloud Translation",
        )

    def test_plain_messages_unchanged(self):
        message = "translation shown for interaction 1580221902440632362"
        self.assertEqual(highlight_message(message), message)
        self.assertEqual(highlight_message("google_translation loaded"), "google_translation loaded")


class FormatterTests(unittest.TestCase):
    def test_no_color_output_has_no_escape_codes(self):
        line = ConsoleFormatter(color=False).format(make_record("click by rafius97 target=en"))
        self.assertNotIn("\033[", line)
        self.assertTrue(line.endswith("click by rafius97 target=en"))

    def test_color_output_highlights_message(self):
        line = ConsoleFormatter(color=True).format(make_record("click by rafius97 target=en"))
        self.assertIn(f"{USER_STYLE}rafius97{RESET}", line)

    def test_user_style_matches_context_menu_tag_color(self):
        self.assertTrue(console_log.TAG_COLORS["Context Menu"].endswith("35m"))
        self.assertTrue(USER_STYLE.endswith("35m"))


if __name__ == "__main__":
    unittest.main()
