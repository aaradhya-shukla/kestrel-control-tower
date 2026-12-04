"""Settings read from the environment. No defaults for anything secret."""

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    pack_path: str | None
    data_dir: Path
    partner_api_url: str
    partner_api_key: str | None
    anthropic_api_key: str | None
    anthropic_model: str
    as_of_override: str | None  # KESTREL_AS_OF: replaces the as-of date derived at build
    data_start_override: str | None  # KESTREL_DATA_START


def get_settings() -> Settings:
    env = os.environ
    return Settings(
        pack_path=env.get("PACK_PATH") or None,
        data_dir=Path(env.get("DATA_DIR") or REPO_ROOT / "data"),
        partner_api_url=env.get("PARTNER_API_URL") or "http://localhost:8088",
        partner_api_key=env.get("PARTNER_API_KEY") or None,
        anthropic_api_key=env.get("ANTHROPIC_API_KEY") or None,
        anthropic_model=env.get("ANTHROPIC_MODEL") or "claude-sonnet-5-5",
        as_of_override=env.get("KESTREL_AS_OF") or None,
        data_start_override=env.get("KESTREL_DATA_START") or None,
    )
