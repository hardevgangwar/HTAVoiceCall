import logging
import os
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

log_path = os.getenv("LOG_PATH", "logs/app.log")  # default path

def setup_logger(name: str = "app_logger"):
    logger = logging.getLogger(name)

    try:
        # Ensure directory exists if path contains folders
        log_dir = os.path.dirname(log_path)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)

        if not logger.handlers:  # Avoid duplicate handlers
            logger.setLevel(logging.INFO)

            # File handler
            file_handler = logging.FileHandler(log_path)
            file_handler.setLevel(logging.INFO)

            # Console handler (to also see logs in Azure Log Stream)
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)

            # Formatter
            formatter = logging.Formatter(
                "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            )
            file_handler.setFormatter(formatter)
            console_handler.setFormatter(formatter)

            # Add both handlers
            logger.addHandler(file_handler)
            logger.addHandler(console_handler)

    except Exception as e:
        print(f"Logger setup failed: {e}", file=sys.stderr)

    return logger


# Create global logger
logger = setup_logger()
