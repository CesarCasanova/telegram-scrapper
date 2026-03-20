# Telegram Channel Scraper

Scans a Telegram channel's message history and bulk-downloads all videos within a date range. Built with **Telethon v1** (user account, MTProto) and **Rich** for terminal output.

---

## Requirements

- Python 3.10+
- A Telegram user account
- API credentials from [my.telegram.org](https://my.telegram.org/apps)
- **Telethon v1** — not v2 (the APIs are incompatible)

---

## Installation

```bash
pip install -r requirements.txt
```

> ⚠️ If you have Telethon v2 installed (`pip show telethon` shows `2.0.0a0`), downgrade first:
> ```bash
> pip install telethon==1.42.0
> ```

---

## Getting your API credentials

1. Go to **https://my.telegram.org/apps**
2. Log in with your Telegram phone number
3. Click **API Development tools**
4. Create a new application (name and platform don't matter)
5. Copy your `api_id` (integer) and `api_hash` (string)

> Keep these secret. The `api_hash` cannot be revoked.

---

## Configuration

Edit `.env`:

```bash
API_ID       = 12345678           # integer from my.telegram.org
API_HASH     = "abcdef1234..."    # string from my.telegram.org
CHANNEL      = "@channel_username"
DOWNLOAD_DIR = "./downloads"      # folder where videos will be saved
```

### Using a private channel (no public username)

Run the helper script to list all your dialogs and find the numeric ID:

```bash
python get_channel_id.py
```

Then set `CHANNEL` to the numeric ID, e.g. `-1001234567890`.

---

## First-time login

On the first run, Telethon will authenticate your account interactively:

1. The terminal will show a QR code
2. Scan it with your Telegram app
3. If you have 2FA enabled, enter your Telegram password when prompted

A `telegram_session.session` file is saved after login. You will not be asked again on the same machine.

> ⚠️ Do not share or commit the `.session` file — it gives full access to your account.

---

## Usage

```bash
# Download all files in the channel (no date filter)
python *_scrapper.py

# Filter by date range
python *_scrapper.py --from 2024-01-01 --to 2024-06-30

# From a specific date until today
python *_scrapper.py --from 2024-06-01

# Target a different channel without editing config.py
python *_scrapper.py --channel @other_channel --from 2024-01-01

# Preview what would be downloaded without actually downloading
python *_scrapper.py --from 2024-01-01 --dry-run
```

### CLI flags

| Flag | Description |
|---|---|
| `--from YYYY-MM-DD` | Only include messages on or after this date |
| `--to YYYY-MM-DD` | Only include messages on or before this date |
| `--channel USERNAME` | Override the channel set in `config.py` |
| `--dry-run` | Scan and list videos found, skip downloading |

---

## Features

### Resumable downloads
Every successfully downloaded file is recorded in `downloads/.downloaded_ids.json` by Telegram message ID. If you interrupt the run (`Ctrl+C`) and re-run, already-downloaded files are skipped automatically.

### Duplicate detection
Files are skipped if they already exist on disk **or** appear in the state file.

### Video detection
Catches both:
- Inline video messages (native mp4, webm, etc.)
- Video files sent as documents (`.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.ts`, `.m4v`)

### Filename format
Files are saved as `{message_id}_{original_name}.ext` to avoid collisions between files with identical names from different messages. If no original filename exists, the pattern `{message_id}_video_{timestamp}.mp4` is used.

### Progress display
- Live scanning status showing messages checked and videos found
- Per-file progress bar with download speed and ETA
- Overall counter (X of N files)

---

## File structure

```
telegram_video_scraper/
├── .env                    # Credentials and settings
├── main.py                 # Main script
├── config.py               # Manage variables
├── get_channel_id.py       # Helper to find private channel IDs
├── requirements.txt
├── telegram_session.session      # Created on first login (do not share)
└── downloads/              # Created automatically
    ├── .downloaded_ids.json    # Resume state (hidden file)
    ├── 123456_video.mp4
    └── ...
```

---

## Troubleshooting

**`telethon.errors.FloodWaitError: X seconds`**
- Telegram is rate-limiting your requests. The library will sleep and retry automatically for short waits. For long waits (>5 min), just re-run later — the resume state ensures nothing is re-downloaded.

**Channel not found / `ValueError`**
- For private channels, use the numeric ID from `get_channel_id.py` instead of a username
- Make sure you are a member of the channel

**Telethon v2 installed by mistake**
```bash
pip install telethon==1.36.0
```