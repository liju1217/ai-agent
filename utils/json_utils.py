import json
import re
from typing import Any, Type


def extract_json(response: str, expected_type: Type = dict) -> Any:
    """Extract a JSON object/array from common LLM response wrappers."""
    text = (response or "").strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()

    if expected_type is list:
        start, end = text.find("["), text.rfind("]")
    else:
        start, end = text.find("{"), text.rfind("}")

    if start == -1 or end == -1 or end < start:
        raise ValueError("响应中没有找到完整 JSON。")

    payload = json.loads(text[start:end + 1])
    if not isinstance(payload, expected_type):
        raise TypeError(f"期望 {expected_type.__name__}，实际为 {type(payload).__name__}。")
    return payload
