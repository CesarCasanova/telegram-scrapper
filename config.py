import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path('.') / '.env.local',override=True)

API_ID       = int(os.getenv("API_ID", ""))
API_HASH     = os.getenv("API_HASH", "")
 
CHANNEL      = os.getenv("CHANNEL", "@your_channel_username")

# Session file stored next to this script
SESSION_NAME = str(Path(__file__).parent / "telegram_session")

# Default download directory
DOWNLOAD_DIR = Path(os.getenv("DOWNLOAD_DIR", Path(__file__).parent / "downloads"))
DOWNLOAD_DIR.mkdir(exist_ok=True)
