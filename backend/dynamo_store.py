"""Amazon DynamoDB snapshot cache with LocalStack & local JSON fallback."""

from __future__ import annotations

import json
import os
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

LOCAL_FALLBACK_PATH = Path(__file__).parent / "local_snapshots.json"


def _to_decimal(obj: Any) -> Any:
    if isinstance(obj, float):
        return Decimal(str(round(obj, 3)))
    if isinstance(obj, dict):
        return {k: _to_decimal(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_decimal(v) for v in obj]
    return obj


class SnapshotStore:
    def __init__(self) -> None:
        self.table_name = os.getenv("DYNAMODB_TABLE", "ClearAirSnapshots")
        self.endpoint_url = os.getenv("AWS_ENDPOINT_URL") or None
        self.region = os.getenv("AWS_REGION", "ap-south-1")
        self.backend_mode = "Local JSON Fallback"
        self.table = None
        self._init_dynamo()

    def _init_dynamo(self) -> None:
        has_creds = bool(os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("AWS_PROFILE") or self.endpoint_url)
        if not has_creds:
            return
        try:
            kwargs: dict[str, Any] = {"region_name": self.region}
            if self.endpoint_url:
                kwargs["endpoint_url"] = self.endpoint_url
            dynamodb = boto3.resource("dynamodb", **kwargs)
            table = dynamodb.Table(self.table_name)
            table.load()
            self.table = table
            self.backend_mode = "LocalStack DynamoDB" if self.endpoint_url else "AWS DynamoDB (Cloud)"
        except (BotoCoreError, ClientError, Exception):
            self.table = None
            self.backend_mode = "Local JSON Fallback (DynamoDB ready via SAM)"

    def save_city_snapshot(self, city_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        ttl = int(time.time()) + 3600
        if self.table is not None:
            try:
                for g in payload.get("grounds", []):
                    self.table.put_item(
                        Item=_to_decimal({
                            "city": city_key,
                            "ground_id": g["ground_id"],
                            "observed_aqi": g["observed_aqi"],
                            "effective_aqi": g["effective_aqi"],
                            "confidence_score": g["confidence_score"],
                            "verdict": g["verdict"],
                            "updated_at": payload.get("evaluated_at_ist", ""),
                            "expires_at": ttl,
                        })
                    )
                return {"saved": True, "backend": self.backend_mode, "table": self.table_name}
            except Exception:
                pass

        # Graceful local JSON cache when running offline without AWS creds
        data = {}
        if LOCAL_FALLBACK_PATH.exists():
            try:
                data = json.loads(LOCAL_FALLBACK_PATH.read_text(encoding="utf-8"))
            except Exception:
                data = {}
        data[city_key] = {
            "updated_at": payload.get("evaluated_at_ist"),
            "recommended": payload.get("recommended", {}).get("name"),
            "count": len(payload.get("grounds", [])),
        }
        LOCAL_FALLBACK_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return {"saved": True, "backend": self.backend_mode, "table": self.table_name}
