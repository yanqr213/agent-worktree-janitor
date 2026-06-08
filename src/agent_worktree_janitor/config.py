"""Configuration loading and validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from .models import JanitorConfig


def load_config(path: str = None) -> JanitorConfig:
    config = JanitorConfig()
    if not path:
        return config
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("config must be a JSON object")
    allowed = set(config.to_dict())
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ValueError(f"unknown config keys: {', '.join(unknown)}")
    for key, value in data.items():
        setattr(config, key, value)
    validate_config(config)
    return config


def validate_config(config: JanitorConfig) -> None:
    for key in ["ignore_patterns", "keep_patterns", "cache_patterns", "build_patterns", "report_patterns"]:
        value = getattr(config, key)
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ValueError(f"{key} must be a list of strings")
    if not isinstance(config.large_file_bytes, int) or config.large_file_bytes < 0:
        raise ValueError("large_file_bytes must be a non-negative integer")
    if not isinstance(config.stale_days, int) or config.stale_days < 0:
        raise ValueError("stale_days must be a non-negative integer")
    if not isinstance(config.fail_score, int) or not 0 <= config.fail_score <= 100:
        raise ValueError("fail_score must be between 0 and 100")


def explain_config(config: JanitorConfig) -> str:
    return json.dumps(config.to_dict(), indent=2, ensure_ascii=False, sort_keys=True)

