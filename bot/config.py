"""Configuration module for Money Baldo bot."""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Telegram Configuration
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
MASTER_TELEGRAM_ID = int(os.getenv("MASTER_TELEGRAM_ID", 0))

# Database Configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/bot.db")

# Spotify Configuration
SPOTIFY_MONTHLY_COST = float(os.getenv("SPOTIFY_MONTHLY_COST", 13.99))

# Debug Mode
DEBUG = os.getenv("DEBUG", "False").lower() == "true"

# Validation
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN not found in environment variables")

if MASTER_TELEGRAM_ID == 0:
    raise ValueError("MASTER_TELEGRAM_ID not found in environment variables")

# Upload Configuration
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
UPLOAD_DIR = "data/uploads"

# Logging Configuration
LOG_DIR = "data/logs"
LOG_FILE = os.path.join(LOG_DIR, "bot.log")

# Ensure directories exist
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
