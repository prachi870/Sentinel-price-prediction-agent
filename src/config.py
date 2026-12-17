import os
from pathlib import Path
from typing import Any
import yaml
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def load_config(config_path: str = "config/settings.yaml") -> dict[str, Any]:
    """Load YAML configuration file."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def get_env_vars() -> dict[str, str]:
    """Get required environment variables."""
    return {
        "APIFY_TOKEN": os.getenv("APIFY_TOKEN", ""),
        "EXA_API_KEY": os.getenv("EXA_API_KEY", ""),
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", ""),
        "GEMINI_API_KEY": os.getenv("GEMINI_API_KEY", ""),
    }


def ensure_directories():
    """Create necessary directories if they don't exist."""
    dirs = [
        "data/raw",
        "data/processed",
        "outputs",
        "config",
    ]
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)
