import argparse
import json
from datetime import datetime, timezone
from rich.console import Console
from rich.table import Table
from telethon.tl.types import (
    MessageMediaDocument,
)
console = Console()

def parse_args():
    parser = argparse.ArgumentParser(description="Telegram channel video scraper")
    parser.add_argument("--channel", default=None, help="Override channel from config")
    parser.add_argument("--from", dest="date_from", default=None, metavar="YYYY-MM-DD")
    parser.add_argument("--to",   dest="date_to",   default=None, metavar="YYYY-MM-DD")
    parser.add_argument("--dry-run", action="store_true", help="List videos without downloading")
    parser.add_argument("--min-duration", dest="min_duration", default=None, type=int, metavar="SECONDS", help="Only download videos longer than this duration in seconds")
    return parser.parse_args()


def parse_date(s: str | None, end_of_day=False) -> datetime | None:
    if not s:
        return None
    dt = datetime.strptime(s, "%Y-%m-%d")
    if end_of_day:
        dt = dt.replace(hour=23, minute=59, second=59)
    return dt.replace(tzinfo=timezone.utc)

# ---------------------------------------------------------------------------
# Resume state helpers
# ---------------------------------------------------------------------------

def load_state(state_file) -> set:
    if state_file.exists():
        with open(state_file) as f:
            return set(json.load(f))
    return set()


def save_state(state_file, ids: set):
    with open(state_file, "w") as f:
        json.dump(list(ids), f)

def get_file_size(message) -> int | None:
    media = message.media
    if isinstance(media, MessageMediaDocument) and media.document:
        return media.document.size
    return None
