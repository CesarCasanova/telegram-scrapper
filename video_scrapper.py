import asyncio
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from telethon.tl.functions.channels import GetFullChannelRequest
from telethon import TelegramClient
from telethon.tl.types import (
    MessageMediaDocument,
    DocumentAttributeVideo,
    DocumentAttributeFilename,
    PeerChannel
)
from rich.console import Console
from rich.table import Table
from rich.progress import (
    Progress,
    BarColumn,
    DownloadColumn,
    TransferSpeedColumn,
    TimeRemainingColumn,
    MofNCompleteColumn,
    TaskProgressColumn,
)
from config import DOWNLOAD_DIR, CHANNEL, SESSION_NAME, API_ID, API_HASH
from utils import parse_args, parse_date, load_state, save_state

console = Console()
DOWNLOAD_PATH = Path(DOWNLOAD_DIR) / "videos"
DOWNLOAD_PATH.mkdir(parents=True, exist_ok=True)

# Resume state file — tracks downloaded message IDs
STATE_FILE = DOWNLOAD_PATH / ".downloaded_video_ids.json"


def print_dry_run_table(messages: list, downloaded_ids: set):
    table = Table(title="Videos found (dry run)", show_lines=False)
    table.add_column("Msg ID", style="dim", justify="right")
    table.add_column("Date", style="cyan")
    table.add_column("Filename")
    table.add_column("Size", justify="right")
    table.add_column("Status")

    for m in messages:
        size = get_file_size(m)
        size_str = f"{size / (1024 * 1024):.1f} MB" if size else "?"
        status = "[dim]already done[/dim]" if m.id in downloaded_ids else "[green]pending[/green]"
        table.add_row(
            str(m.id),
            m.date.strftime("%Y-%m-%d %H:%M"),
            build_filename(m),
            size_str,
            status,
        )

    console.print(table)

# ---------------------------------------------------------------------------
# Video detection
# ---------------------------------------------------------------------------

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".ts", ".m4v"}


def is_video(message, min_duration: int | None = None) -> bool:
    media = message.media
    if not isinstance(media, MessageMediaDocument) or not media.document:
        return False
    for attr in media.document.attributes:
        if isinstance(attr, DocumentAttributeVideo):
            if min_duration and attr.duration < min_duration:
                return False  # too short, skip
            return True
    for attr in media.document.attributes:
        if isinstance(attr, DocumentAttributeFilename):
            if Path(attr.file_name).suffix.lower() in VIDEO_EXTENSIONS:
                return True
        
    return False


def get_original_filename(message) -> str | None:
    media = message.media
    if isinstance(media, MessageMediaDocument) and media.document:
        for attr in media.document.attributes:
            if isinstance(attr, DocumentAttributeFilename):
                return attr.file_name
    return None


def build_filename(message) -> str:
    original = get_original_filename(message)
    if original:
        base = original
    else:
        ts = message.date.strftime("%Y%m%d_%H%M%S")
        base = f"video_{ts}_{message.id}.mp4"

    safe = "".join(c if c.isalnum() or c in "._- " else "_" for c in base)

    # Prefix with message ID to avoid collisions with same-named files
    stem = Path(safe).stem
    suffix = Path(safe).suffix or ".mp4"
    return f"{message.id}_{stem}{suffix}"


def get_file_size(message) -> int | None:
    media = message.media
    if isinstance(media, MessageMediaDocument) and media.document:
        return media.document.size
    return None

# ---------------------------------------------------------------------------
# Resolve channel
# ---------------------------------------------------------------------------

async def resolve_channel(client: TelegramClient, channel: str):
    with console.status("[bold]Resolving channel...[/bold]"):
        console.print(f"[green]Channel:[/green] {str(channel).startswith('-100')}")
        if (str(channel).startswith("-100")):
            # Strip the -100 prefix Telegram adds to channel IDs
            channel_id = int(str(channel).replace("-100", ""))
            await client.get_dialogs()  # populate cache
            try:
                entity = await client.get_entity(PeerChannel(channel_id))
            except ValueError as ex:
                console.print(f"[red]Error:[/red] {ex}")
                # Last resort: join via access — works if you're a member
                entity = await client(GetFullChannelRequest(PeerChannel(channel_id)))
                entity = entity.chats[0]
        else:
            entity = await client.get_entity(channel)
    console.print(f"[green]Channel:[/green] {entity}")
    return entity

# ---------------------------------------------------------------------------
# Scanning
# ---------------------------------------------------------------------------

async def scan_channel(
    client: TelegramClient,
    channel: str,
    date_from: datetime | None,
    date_to: datetime | None,
    min_duration:int | None = None
) -> list:
    """Return list of video messages within the date range."""
    videos = []

    console.print(f"\n[bold cyan]🔍 Scanning channel:[/bold cyan] {channel}")
    if date_from:
        console.print(f"   From : [green]{date_from.date()}[/green]")
    if date_to:
        console.print(f"   To   : [green]{date_to.date()}[/green]")
    console.print()

    # iter_messages goes newest → oldest by default
    # offset_date filters messages BEFORE that date (we use it as upper bound)
    kwargs = {}
    if date_to:
        kwargs["offset_date"] = date_to

    scanned = 0
    with console.status("[bold]Scanning messages...[/bold]") as status:
        async for message in client.iter_messages(channel, **kwargs):
            scanned += 1

            msg_date = message.date.replace(tzinfo=timezone.utc)

            # Stop once we go past the lower bound
            if date_from and msg_date < date_from:
                break

            if is_video(message, min_duration):
                videos.append(message)
                status.update(
                    f"[bold]Scanning...[/bold] {scanned} messages checked, "
                    f"[green]{len(videos)} videos found[/green]"
                )

    console.print(
        f"[bold]Scan complete:[/bold] {scanned} messages checked, "
        f"[green]{len(videos)} videos found[/green]\n"
    )
    return videos


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

async def download_videos(
    client: TelegramClient,
    channel: str,
    date_from: datetime | None,
    date_to: datetime | None,
    dry_run: bool = False,
    min_duration: int | None = None
):

    # Populate session cache so numeric IDs can be resolved
    entity = await resolve_channel(client, channel)
    messages = await scan_channel(client, entity, date_from, date_to, min_duration)

    if not messages:
        console.print("[yellow]No videos found in the specified range.[/yellow]")
        return
    
    downloaded_ids = load_state(STATE_FILE)

    pending = [m for m in messages if m.id not in downloaded_ids]
    skipped = len(messages) - len(pending)

    console.print(f"[bold]Videos to download :[/bold] {len(pending)}")
    if skipped:
        console.print(f"[dim]Already downloaded  : {skipped} (skipped)[/dim]")

    if dry_run:
        print_dry_run_table(messages, downloaded_ids)
        return

    if not pending:
        console.print("\n[green]✅ Nothing new to download.[/green]")
        return

    console.print()

    with Progress(
        "[progress.description]{task.description}",
        MofNCompleteColumn(),
        TaskProgressColumn(),
        BarColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        overall = progress.add_task("[bold cyan]Overall", total=len(pending))

        for message in pending:
            filename = build_filename(message)
            dest = DOWNLOAD_PATH / filename
            size = get_file_size(message)
            size_str = f"{size / (1024*1024):.1f} MB" if size else "? MB"

            file_task = progress.add_task(
                f"[green]{filename[:45]}[/green] ({size_str})",
                total=size,
            )

            def make_callback(task_id):
                def callback(received, total):
                    progress.update(task_id, completed=received, total=total)
                return callback

            try:
                await client.download_media(
                    message,
                    file=str(dest),
                    progress_callback=make_callback(file_task),
                )
                downloaded_ids.add(message.id)
                save_state(STATE_FILE,downloaded_ids)
            except Exception as e:
                console.print(f"[red]❌ Failed {filename}: {e}[/red]")
            finally:
                progress.remove_task(file_task)
                progress.advance(overall)

    console.print(f"\n[bold green]✅ Done! Files saved to:[/bold green] {DOWNLOAD_PATH.resolve()}")


async def scrapper():
    args = parse_args()
    channel = args.channel or CHANNEL
    date_from = parse_date(args.date_from)
    date_to   = parse_date(args.date_to, end_of_day=True)

    console.rule("[bold magenta]Telegram Video Scraper[/bold magenta]")

    async with TelegramClient(SESSION_NAME, API_ID, API_HASH) as client:
        me = await client.get_me()
        console.print(f"[green]🔐 Logged in as:[/green] {me.first_name} (@{me.username})")

        await download_videos(client, channel, date_from, date_to, dry_run=args.dry_run, min_duration=args.min_duration)



try:
    asyncio.run(scrapper())
except KeyboardInterrupt:
    console.print("\n[yellow]👋 Interrupted — progress saved. Re-run to resume.[/yellow]")
