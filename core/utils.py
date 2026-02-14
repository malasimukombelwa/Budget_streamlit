from __future__ import annotations
import json, uuid, datetime
from typing import Any, Dict, Optional

def uid(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex}"

def now_iso() -> str:
    return datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

def to_json(data: Optional[Dict[str, Any]]) -> Optional[str]:
    if data is None:
        return None
    return json.dumps(data, ensure_ascii=False, default=str)

def money(x: float) -> float:
    return round(float(x or 0), 2)
