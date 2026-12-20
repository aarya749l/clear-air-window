"""FastAPI + Mangum (AWS Lambda) entrypoint for Clear Air Window."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from mangum import Mangum
from pydantic import BaseModel

load_dotenv()

from agent import STRANDS_INSTALLED, ask_practice_agent
from dynamo_store import SnapshotStore
from grounds_data import ACTIVITY_THRESHOLDS, CITIES
from scoring import evaluate_city_grounds

app = FastAPI(
    title="Clear Air Window API",
    description="Winter Smog Outdoor & Practice Planner built with AWS Strands Agents, Lambda, and DynamoDB",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store = SnapshotStore()
STATIC_INDEX = Path(__file__).parent / "static" / "index.html"


class CoachRequest(BaseModel):
    city: str = "mumbai"
    activity: str = "cricket"
    mode: str = "live"
    question: str = "Which ground and 2-hour slot should we pick for practice?"


@app.get("/", response_class=HTMLResponse)
async def serve_dashboard() -> HTMLResponse:
    return HTMLResponse(content=STATIC_INDEX.read_text(encoding="utf-8"))


@app.get("/api/meta")
async def get_meta() -> dict[str, Any]:
    return {
        "cities": [{"key": k, "name": v["name"]} for k, v in CITIES.items()],
        "activities": [{"key": k, "label": v["label"]} for k, v in ACTIVITY_THRESHOLDS.items()],
        "aws_stack": {
            "strands_agents_sdk": "Active" if STRANDS_INSTALLED else "Ready (install strands-agents)",
            "dynamodb_store": store.backend_mode,
            "compute": "AWS Lambda (Mangum) / SAM",
            "scheduler": "Amazon EventBridge (30m)",
        },
    }


@app.get("/api/evaluate")
async def api_evaluate(
    city: str = Query("mumbai"),
    activity: str = Query("cricket"),
    mode: str = Query("live", pattern="^(live|patchy_smog)$"),
) -> dict[str, Any]:
    result = await evaluate_city_grounds(city_key=city, activity=activity, mode=mode)
    cache_status = store.save_city_snapshot(city, result)
    result["aws_cache"] = cache_status
    return result


@app.post("/api/coach")
async def api_coach(req: CoachRequest) -> dict[str, Any]:
    city_eval = await evaluate_city_grounds(city_key=req.city, activity=req.activity, mode=req.mode)
    reply = ask_practice_agent(req.question, city_eval)
    return {
        **reply,
        "city": city_eval["city_name"],
        "recommended_ground": city_eval["recommended"]["name"],
    }


# AWS Lambda handler via Mangum (referenced by template.yaml)
handler = Mangum(app)
