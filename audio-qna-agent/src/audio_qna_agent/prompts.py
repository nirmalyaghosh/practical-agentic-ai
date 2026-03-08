import json

from functools import lru_cache
from pathlib import Path
from typing import (
    Any,
    Dict,
    Optional,
)

from audio_qna_agent.app_logger import get_logger


logger = get_logger(__name__)


def get_prompt(key: str) -> str:
    """
    Get a prompt by key, joining lines into a
    single string.
    """
    prompts = load_prompts()
    if key not in prompts:
        raise KeyError(
            f"Prompt key '{key}' not found"
        )
    entry = prompts[key]
    if "system_prompt_lines" in entry:
        return "\n".join(
            entry["system_prompt_lines"],
        )
    raise KeyError(
        f"No system_prompt_lines for key '{key}'"
    )


@lru_cache(maxsize=1)
def load_prompts(
    prompt_json_file_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Load prompts from JSON file with LRU cache.
    """
    if prompt_json_file_path:
        p = Path(prompt_json_file_path)
    else:
        p = Path(__file__).parent / "prompts.json"
    if not p.exists():
        raise FileNotFoundError(
            f"prompts.json not found at {p}"
        )
    logger.debug(f"Loading prompts from {p}...")
    return json.loads(
        p.read_text(encoding="utf-8"),
    )
