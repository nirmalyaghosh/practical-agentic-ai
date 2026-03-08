import os

from pathlib import Path
from typing import (
    Any,
    Optional,
)

from dotenv import load_dotenv

from audio_qna_agent.app_logger import get_logger


logger = get_logger(__name__)
dotenv_file_name = "audio-qna-agent.env"
dotenv_path = (
    Path(__file__).parent.parent.parent
    / dotenv_file_name
)
load_dotenv(dotenv_path)

# Add FFMPEG_DIR to PATH if set, so subprocess
# calls to ffmpeg work without requiring a shell
# restart after installation.
_ffmpeg_dir = os.getenv("FFMPEG_DIR")
if _ffmpeg_dir and _ffmpeg_dir not in os.environ.get(
    "PATH", "",
):
    os.environ["PATH"] = (
        _ffmpeg_dir + os.pathsep
        + os.environ.get("PATH", "")
    )


class Settings():
    """
    Application settings loaded from environment
    variables.
    """

    openai_api_key: str = os.getenv(
        "OPENAI_API_KEY", default="not-set",
    )
    model_name: str = os.getenv(
        "MODEL_NAME", default="gpt-4o-mini",
    )
    temperature: float = float(
        os.getenv("TEMPERATURE", default="0.1"),
    )

    hf_token: str = os.getenv(
        "HF_TOKEN", default="not-set",
    )

    output_dir: Path = Path(
        os.getenv("OUTPUT_DIR", default="output"),
    )

    def __init__(self, **kwargs: Any):
        """
        Initialise settings and create required
        directories.
        """
        super().__init__(**kwargs)
        try:
            self.output_dir.mkdir(
                parents=True, exist_ok=True,
            )
        except PermissionError as e:
            error_msg = (
                "Permission denied creating "
                f"directories: {e}"
            )
            logger.error(error_msg)
            raise
        except OSError as e:
            error_msg = (
                f"Error creating directories: {e}"
            )
            logger.error(error_msg)
            raise


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """
    Get global settings instance.
    """
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """
    Reset settings (mainly for testing).
    """
    global _settings
    _settings = None
