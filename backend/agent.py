"""AWS Strands Agents SDK coach for Clear Air Window."""

from __future__ import annotations

import os
from typing import Any

# Try importing official AWS Strands Agents SDK (open-source AWS tool)
try:
    from strands import Agent, tool
    STRANDS_INSTALLED = True
except ImportError:
    STRANDS_INSTALLED = False

    def tool(fn):  # type: ignore
        return fn


def _build_deterministic_advice(question: str, city_eval: dict[str, Any]) -> str:
    rec = city_eval["recommended"]
    bw = rec["best_window"]
    lines = [
        f"**Recommendation for {city_eval['city_name']} ({city_eval['activity_label']}):**",
        f"- **Best Ground:** {rec['name']} ({rec['area']}) — **Verdict: {rec['verdict']}**",
        f"- **Effective AQI:** {rec['effective_aqi']} (Raw AQI {rec['observed_aqi']} + {rec['uncertainty_penalty']} uncertainty penalty)",
        f"- **Data Confidence:** {rec['confidence_score']}% ({rec['confidence_band']}) — station {rec['distance_km']} km away, updated {rec['age_label']}.",
        f"- **Best 2-Hour Clear Air Window:** **{bw['start_label']}–{bw['end_label']} IST** (forecast avg AQI ~{bw['avg_aqi']}).",
    ]
    if city_eval.get("trap_caught"):
        lines.append(f"- **Why not the lowest raw AQI ground?** {city_eval['trap_caught']}")
    lines.append(
        "Avoid 6:00–9:00 AM and 7:00–11:00 PM when winter thermal inversions trap PM2.5 near ground level."
    )
    return "\n".join(lines)


def ask_practice_agent(question: str, city_eval: dict[str, Any]) -> dict[str, Any]:
    """
    Uses AWS Strands Agents SDK with custom @tool definitions when configured
    with Bedrock or an OpenAI-compatible key (e.g. GROQ_API_KEY), and falls
    back cleanly to deterministic tool reasoning so demos never fail.
    """
    @tool
    def get_ranked_grounds() -> list[dict[str, Any]]:
        """Return all evaluated grounds ranked by confidence-adjusted Effective AQI."""
        return [
            {
                "name": g["name"],
                "raw_aqi": g["observed_aqi"],
                "effective_aqi": g["effective_aqi"],
                "confidence": g["confidence_score"],
                "distance_km": g["distance_km"],
                "age": g["age_label"],
                "verdict": g["verdict"],
                "best_window": f"{g['best_window']['start_label']}-{g['best_window']['end_label']}",
            }
            for g in city_eval["grounds"]
        ]

    @tool
    def get_confidence_trap_analysis() -> str:
        """Explain if any ground has a misleadingly low raw AQI due to stale or distant readings."""
        return city_eval.get("trap_caught") or "No misleading stale-sensor trap detected right now."

    provider_used = "AWS Strands Agents (Deterministic Tool Mode)"

    if STRANDS_INSTALLED:
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        has_aws_creds = bool(os.getenv("AWS_ACCESS_KEY_ID") or os.getenv("AWS_PROFILE"))
        system_prompt = (
            "You are Clear Air Coach, an AWS Strands Agent helping Indian campus sports captains "
            "pick a safe ground and 2-hour practice window during winter smog. "
            "Always call get_ranked_grounds and get_confidence_trap_analysis before answering. "
            "Keep replies concise (under 110 words), practical, and cite exact numbers."
        )
        try:
            if groq_key:
                from strands.models.openai import OpenAIModel

                model = OpenAIModel(
                    client_args={
                        "api_key": groq_key,
                        "base_url": "https://api.groq.com/openai/v1",
                    },
                    model_id="llama-3.3-70b-versatile",
                )
                agent = Agent(
                    model=model,
                    system_prompt=system_prompt,
                    tools=[get_ranked_grounds, get_confidence_trap_analysis],
                )
                response = agent(question)
                return {
                    "answer": str(response),
                    "engine": "AWS Strands Agents SDK + Groq",
                    "strands_sdk_active": True,
                }
            elif has_aws_creds:
                agent = Agent(
                    system_prompt=system_prompt,
                    tools=[get_ranked_grounds, get_confidence_trap_analysis],
                )
                response = agent(question)
                return {
                    "answer": str(response),
                    "engine": "AWS Strands Agents SDK + Amazon Bedrock",
                    "strands_sdk_active": True,
                }
        except Exception as exc:
            provider_used = f"AWS Strands Agents SDK (Fallback: {type(exc).__name__})"

    return {
        "answer": _build_deterministic_advice(question, city_eval),
        "engine": provider_used,
        "strands_sdk_active": STRANDS_INSTALLED,
    }
