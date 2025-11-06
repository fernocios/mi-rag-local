# Utility helpers for logging and SIM AI response handling.
import json
import logging
from typing import Any


LOGGER_NAME = "mcp_gateway"


def get_logger() -> logging.Logger:
    """Return a module-level logger configured for console output."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
        )
        logger.addHandler(handler)
    return logger


logger = get_logger()


def log_stage(stage: str, detail: str | None = None) -> None:
    """Log the main pipeline stages to keep troubleshooting simple."""
    message = stage if detail is None else f"{stage}: {detail}"
    logger.info(message)


def extract_sim_ai_content(payload: Any) -> str:
    """Extract human-readable content from diverse SIM AI payloads."""
    if payload is None:
        return ""

    if isinstance(payload, str):
        return payload

    if isinstance(payload, (int, float, bool)):
        return str(payload)

    if isinstance(payload, dict):
        candidate_keys = ("content", "result", "output", "text", "message")
        for key in candidate_keys:
            if key in payload:
                value = payload[key]
                extracted = extract_sim_ai_content(value)
                if extracted:
                    return extracted
        return json.dumps(payload)

    if isinstance(payload, (list, tuple)):
        for item in payload:
            extracted = extract_sim_ai_content(item)
            if extracted:
                return extracted
        return json.dumps(payload)

    return str(payload)
