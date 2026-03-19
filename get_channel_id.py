"""
get_channel_id.py — Helper utility to look up a Telegram channel's numeric ID.

Usage:
    python get_channel_id.py
"""

import asyncio
from telethon import TelegramClient
from config import API_ID, API_HASH, SESSION_NAME
import qrcode
import telethon.tl.functions as functions

from rich.console import Console
from rich.table import Table
from rich import box

console = Console()

KIND_STYLES = {
    "Channel": ("📢", "magenta"),
    "Chat":    ("👥", "cyan"),
    "User":    ("👤", "green"),
}
 

async def main():
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.connect()

    if not await client.is_user_authorized():
        qr = await client.qr_login()
        print("\n📱 QR-Code scannen:")

        # ASCII QR ohne console-Module
        qr_img = qrcode.QRCode(border=1)
        qr_img.add_data(qr.url)
        qr_img.make(fit=True)

        # ASCII-Ausgabe
        qr_matrix = qr_img.get_matrix()
        for row in qr_matrix:
            print("".join("██" if cell else "  " for cell in row))

        await qr.wait()

    me = await client.get_me()

    
    console.print(f"[green]🔐 Logged in as:[/green] {me.first_name} (@{me.username})\n")
 
    table = Table(
        box=box.ROUNDED,
        show_lines=False,
        highlight=True,
        title="Your Dialogs",
    )
    table.add_column("ID", style="dim", justify="right", no_wrap=True)
    table.add_column("Type", justify="center", no_wrap=True)
    table.add_column("Name")
    table.add_column("Username", style="dim")

    count = 0
    with console.status("[bold]Loading dialogs...[/bold]"):
        async for dialog in client.iter_dialogs():
            kind = type(dialog.entity).__name__
            if kind == "Channel":
                name = dialog.name or "—"
                username = getattr(dialog.entity, "username", None) or "—"

                emoji, color = KIND_STYLES.get(kind, ("💬", "white"))
                table.add_row(
                    str(dialog.id),
                    f"[{color}]{emoji} {kind}[/{color}]",
                    name,
                    f"@{username}" if username != "—" else "—",
                )
                count += 1

    console.print(table)
    console.print(f"\n[dim]{count} dialog(s) shown.[/dim]")
    console.print(
        "\n[bold]Tip:[/bold] Copy the [bold]ID[/bold] of a private channel "
        "and set it as [cyan]CHANNEL[/cyan] in [cyan]config.py[/cyan]."
    )
    
    await client.disconnect()

asyncio.run(main())