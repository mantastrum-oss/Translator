"""Unified, easy-to-scan console logging for the bot.

Every line has the same shape:

    HH:MM:SS  LEVEL  Tag        message

Time is always local (Europe/Helsinki, falling back to fixed GMT+3), for both
the bot's own events and library loggers.
"""

import logging
import os
import re
import sys
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("Europe/Helsinki")
except Exception:  # tzdata missing
    LOCAL_TZ = timezone(timedelta(hours=3))

RESET = "\033[0m"
DIM = "\033[2m"
LEVEL_STYLE = {
    "DEBUG": ("DEBUG", "\033[90m"),
    "INFO": ("INFO ", "\033[32m"),
    "WARNING": ("WARN ", "\033[33;1m"),
    "ERROR": ("ERROR", "\033[31;1m"),
    "CRITICAL": ("CRIT ", "\033[41;97;1m"),
}
TAG_COLORS = {
    "Button": "\033[36m",
    "Context Menu": "\033[35m",
    "Language Select": "\033[34m",
    "Translate": "\033[96m",
    "Quota": "\033[93m",
    "Storage": "\033[94m",
    "Blocks": "\033[91m",
    "Payments": "\033[92m",
}
LOGGER_TAGS = {
    "TranslationCopilot": "Translate",
    "UserQuota": "Quota",
    "Payments": "Payments",
    "discord.client": "Discord",
    "discord.gateway": "Discord",
    "discord.http": "Discord",
}
TAG_WIDTH = 15

# Highlights inside the message text (only when colors are on).
USER_STYLE = "\033[1;35m"  # bold, same magenta as the "Context Menu" tag
SUCCESS_STYLE = "\033[1;32m"
FAILURE_STYLE = "\033[1;31m"
PROVIDER_STYLES = {
    "Madlad CTranslate2": "\033[1;38;5;208m",  # orange: our self-hosted model
    "DeepL": "\033[1;38;2;15;163;224m",
}
GOOGLE_BLUE = "\033[1;38;2;66;133;244m"
GOOGLE_RED = "\033[1;38;2;234;67;53m"
GOOGLE_YELLOW = "\033[1;38;2;251;188;5m"
GOOGLE_GREEN = "\033[1;38;2;52;168;83m"
GOOGLE_LETTER_STYLES = (GOOGLE_BLUE, GOOGLE_RED, GOOGLE_YELLOW, GOOGLE_BLUE, GOOGLE_GREEN, GOOGLE_RED)
# One pass with alternatives, so highlights never nest (e.g. a username containing "Google").
HIGHLIGHT_PATTERN = re.compile(
    r"\b(?P<user_prefix>by|user) (?P<user>[^\s]{1,64}?)(?=[:,.]?(?:\s|$))"
    r"|(?P<provider>Madlad CTranslate2|DeepL)"
    r"|(?P<google>\bGoogle\b)"
    r"|(?P<success>\b(?i:succeeded)\b)"
    r"|(?P<failure>\b(?i:failed)\b)"
)


def _highlight_match(match: re.Match) -> str:
    if match.group("user"):
        return f"{match.group('user_prefix')} {USER_STYLE}{match.group('user')}{RESET}"
    if match.group("provider"):
        return f"{PROVIDER_STYLES[match.group('provider')]}{match.group('provider')}{RESET}"
    if match.group("google"):
        letters = "".join(
            f"{style}{letter}" for style, letter in zip(GOOGLE_LETTER_STYLES, match.group("google"))
        )
        return f"{letters}{RESET}"
    if match.group("success"):
        return f"{SUCCESS_STYLE}{match.group('success')}{RESET}"
    return f"{FAILURE_STYLE}{match.group('failure')}{RESET}"


def highlight_message(message: str) -> str:
    """Add bold/colored highlights to usernames, providers and outcomes in a log message."""
    return HIGHLIGHT_PATTERN.sub(_highlight_match, message)
ERROR_WORDS = ("failed", "error", "exception")
WARNING_WORDS = ("denied", "refused", "timeout")


def get_timestamp() -> str:
    return datetime.now(LOCAL_TZ).strftime("%H:%M:%S")


def _enable_ansi() -> bool:
    if os.environ.get("NO_COLOR") or not sys.stderr.isatty():
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-12)
            mode = ctypes.c_uint()
            if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                return False
            return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
        except Exception:
            return False
    return True


class ConsoleFormatter(logging.Formatter):
    def __init__(self, color: bool):
        super().__init__()
        self.color = color

    def formatTime(self, record, datefmt=None):  # noqa: N802 - logging API
        return datetime.fromtimestamp(record.created, LOCAL_TZ).strftime("%H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        label, level_color = LEVEL_STYLE.get(record.levelname, (record.levelname[:5].ljust(5), ""))
        tag = getattr(record, "tag", None) or LOGGER_TAGS.get(record.name, record.name)
        message = record.getMessage()
        if record.exc_info:
            message = f"{message}\n{self.formatException(record.exc_info)}"
        time_text = self.formatTime(record)
        tag_text = tag[:TAG_WIDTH].ljust(TAG_WIDTH)
        if not self.color:
            return f"{time_text}  {label}  {tag_text} {message}"
        tag_color = TAG_COLORS.get(tag, "\033[37m")
        return (
            f"{DIM}{time_text}{RESET}  {level_color}{label}{RESET}  "
            f"{tag_color}{tag_text}{RESET} {highlight_message(message)}"
        )


_configured = False


def setup_logging(level: int = logging.INFO) -> None:
    global _configured
    if _configured:
        return
    _configured = True
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(ConsoleFormatter(_enable_ansi()))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    logging.getLogger("discord").setLevel(logging.WARNING)


bot_logger = logging.getLogger("bot")


def log(tag: str, message: str, level: int | None = None) -> None:
    """Log a tagged bot event; failures become ERROR and soft problems WARNING automatically."""
    if level is None:
        lowered = message.lower()
        if any(word in lowered for word in ERROR_WORDS):
            level = logging.ERROR
        elif any(word in lowered for word in WARNING_WORDS):
            level = logging.WARNING
        else:
            level = logging.INFO
    bot_logger.log(level, message, extra={"tag": tag})
