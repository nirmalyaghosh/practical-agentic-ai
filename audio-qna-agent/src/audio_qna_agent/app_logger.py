import logging
import logging.handlers
import os
import platform

from pathlib import Path
from typing import (
    Any,
    Dict,
)


try:
    from concurrent_log_handler import (
        ConcurrentTimedRotatingFileHandler,
    )
    concurrent_handler_available = True
except ImportError:
    concurrent_handler_available = False


def get_logger(name: str) -> logging.Logger:
    """
    Creates and returns a logger with console and
    file handlers.
    """
    module_name = os.environ.get(
        "MODULE_NAME",
        "audio-qna-agent",
    )

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if logger.handlers:
        return logger

    logging_config = _setup_logging_config()

    log_format = (
        "%(asctime)s - %(name)s - "
        "%(levelname)s - %(message)s"
    )
    formatter = logging.Formatter(log_format)

    ch = logging.StreamHandler()
    ch.setLevel(logging.WARNING)
    ch.setFormatter(formatter)

    default_log_dir = Path("logs")
    default_log_dir.mkdir(parents=True, exist_ok=True)
    default_log_path = (
        default_log_dir / f"{module_name}.log"
    )
    log_file_path = Path(
        logging_config.get(
            "log_file_path",
            str(default_log_path),
        )
    )
    log_file_path.parent.mkdir(
        parents=True, exist_ok=True,
    )

    backup_count = logging_config.get(
        "backup_count", 5,
    )

    is_windows = platform.system() == "Windows"

    if is_windows and concurrent_handler_available:
        file_handler = (
            ConcurrentTimedRotatingFileHandler(
                log_file_path,
                when="midnight",
                interval=1,
                backupCount=backup_count,
                encoding="utf-8",
                use_gzip=False,
            )
        )
    else:
        file_handler = (
            logging.handlers.TimedRotatingFileHandler(
                log_file_path,
                when="midnight",
                interval=1,
                backupCount=backup_count,
                encoding="utf-8",
                delay=True,
                atTime=None,
                utc=False,
            )
        )

    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    logger.addHandler(ch)
    logger.addHandler(file_handler)

    return logger


def _setup_logging_config() -> Dict[str, Any]:
    """
    Helper function used to setup the logging
    configuration from environment variables.
    """
    module_name = os.environ.get(
        "MODULE_NAME", "audio-qna-agent",
    )
    key_prefix = module_name.upper().replace(
        "-", "_",
    )
    log_file = os.environ.get(
        f"{key_prefix}_LOG_FILE_PATH",
    )
    backup_count = os.environ.get(
        f"{key_prefix}_BACKUP_COUNT", 5,
    )

    log_config: Dict[str, Any] = {}

    if log_file:
        log_config["log_file_path"] = log_file
    if backup_count:
        try:
            log_config["backup_count"] = int(
                backup_count,
            )
        except ValueError:
            pass

    return log_config
