"""
AI Analysis router.

Uses GitHub Models (Azure OpenAI backed by a GitHub fine-grained PAT) to
analyse OBD / trip data for a vehicle and return risk assessments, root
causes, and maintenance recommendations.

Environment variables required:
    GITHUB_TOKEN  — a GitHub fine-grained personal access token with at
                    least read:models scope (or a classic PAT).

The token is intentionally NOT stored in the database; it must be supplied
at runtime via the environment or the request header X-GitHub-Token.
"""
from __future__ import annotations

import json

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.schemas.schemas import AIAnalysisResponse
from app.services import crud

router = APIRouter(prefix="/ai", tags=["ai-analysis"])

# GitHub Models endpoint — free to use with a GitHub PAT
_GITHUB_MODELS_BASE = "https://models.inference.ai.azure.com"
_MODEL = "gpt-4o-mini"

_VALID_LEVELS = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
_VALID_CONFIDENCE = {"LOW", "MEDIUM", "HIGH"}


def _normalize_level(value: object, default: str = "MEDIUM") -> str:
    normalized = str(value or default).strip().upper()
    return normalized if normalized in _VALID_LEVELS else default


def _normalize_confidence(value: object, default: str = "MEDIUM") -> str:
    normalized = str(value or default).strip().upper()
    return normalized if normalized in _VALID_CONFIDENCE else default


def _normalize_priority(value: object, default: str = "MEDIUM") -> str:
    normalized = str(value or default).strip().upper()
    return normalized if normalized in {"LOW", "MEDIUM", "HIGH"} else default


def _coerce_list(value: object) -> list:
    return value if isinstance(value, list) else []


def _normalize_issue(issue: object) -> dict | None:
    if isinstance(issue, str):
        return {
            "title": issue,
            "severity": "MEDIUM",
            "details": "",
            "evidence": "",
        }
    if not isinstance(issue, dict):
        return None

    title = str(issue.get("title") or issue.get("issue") or "").strip()
    if not title:
        return None

    return {
        "title": title,
        "severity": _normalize_level(issue.get("severity"), default="MEDIUM"),
        "details": str(issue.get("details") or issue.get("description") or "").strip(),
        "evidence": str(issue.get("evidence") or issue.get("supporting_data") or "").strip(),
    }


def _normalize_action(action: object) -> dict | None:
    if isinstance(action, str):
        return {
            "action": action,
            "priority": "MEDIUM",
            "owner": "Fleet Manager",
            "timeline": "Next review cycle",
        }
    if not isinstance(action, dict):
        return None

    action_text = str(action.get("action") or action.get("recommendation") or "").strip()
    if not action_text:
        return None

    return {
        "action": action_text,
        "priority": _normalize_priority(action.get("priority"), default="MEDIUM"),
        "owner": str(action.get("owner") or "Fleet Manager").strip(),
        "timeline": str(action.get("timeline") or "Next review cycle").strip(),
    }


def _normalize_report(data: dict, raw_content: str) -> AIAnalysisResponse:
    top_issues = [
        normalized
        for normalized in (_normalize_issue(item) for item in _coerce_list(data.get("top_issues")))
        if normalized is not None
    ][:3]

    likely_causes = [
        str(item).strip()
        for item in _coerce_list(data.get("likely_causes"))
        if str(item).strip()
    ][:6]

    recommended_next_actions = [
        normalized
        for normalized in (_normalize_action(item) for item in _coerce_list(data.get("recommended_next_actions")))
        if normalized is not None
    ][:5]

    return AIAnalysisResponse(
        risk_level=_normalize_level(data.get("risk_level"), default="UNKNOWN"),
        risk_score=data.get("risk_score"),
        summary=str(data.get("summary") or "").strip(),
        urgency_level=_normalize_level(data.get("urgency_level"), default="MEDIUM"),
        confidence_level=_normalize_confidence(data.get("confidence_level"), default="MEDIUM"),
        confidence_reason=str(data.get("confidence_reason") or "").strip(),
        top_issues=top_issues,
        likely_causes=likely_causes,
        recommended_next_actions=recommended_next_actions,
        raw_response=raw_content,
    )


def _build_prompt(vehicle, trips) -> str:
    """Build a structured prompt from vehicle + trip data."""

    veh_str = (
        f"Vehicle: {vehicle.year} {vehicle.make} {vehicle.model} "
        f"(Plate: {vehicle.plate}, Policy: {vehicle.policy_number}, "
        f"Owner: {vehicle.owner_name})"
    )

    if not trips:
        return (
            f"{veh_str}\n\n"
            "No trip data is available yet for this vehicle. "
            "Please provide general advice on what OBD metrics to monitor."
        )

    trip_lines: list[str] = []
    for i, t in enumerate(trips[:20], 1):  # cap at 20 most-recent trips
        parts = [f"Trip {i} ({t.started_at.strftime('%Y-%m-%d %H:%M') if t.started_at else 'N/A'})"]
        if t.duration_sec is not None:
            parts.append(f"duration={t.duration_sec:.0f}s")
        if t.distance_mi is not None:
            parts.append(f"dist={t.distance_mi:.1f}mi")
        if t.avg_speed_mph is not None:
            parts.append(f"avgSpeed={t.avg_speed_mph:.0f}mph")
        if t.max_speed_mph is not None:
            parts.append(f"maxSpeed={t.max_speed_mph:.0f}mph")
        if t.avg_rpm is not None:
            parts.append(f"avgRPM={t.avg_rpm:.0f}")
        if t.max_rpm is not None:
            parts.append(f"maxRPM={t.max_rpm:.0f}")
        if t.max_temp_f is not None:
            parts.append(f"maxCoolantTemp={t.max_temp_f:.0f}°F")
        if t.overall_mpg is not None:
            parts.append(f"MPG={t.overall_mpg:.1f}")
        if t.driver_score is not None:
            parts.append(f"driverScore={t.driver_score:.0f}/100({t.driver_grade})")
        if t.hard_brakes is not None:
            parts.append(f"hardBrakes={t.hard_brakes}")
        if t.hard_accels is not None:
            parts.append(f"hardAccels={t.hard_accels}")
        if t.high_rpm_events is not None:
            parts.append(f"highRPMEvents={t.high_rpm_events}")
        if t.speeding_events is not None:
            parts.append(f"speedingEvents={t.speeding_events}")
        if t.trip_stress_score is not None:
            parts.append(f"engineStress={t.trip_stress_score:.0f}/100")
        if t.city_pct is not None:
            parts.append(
                f"drivingPattern=city:{t.city_pct:.0f}%/"
                f"hwy:{t.highway_pct:.0f}%/"
                f"agg:{t.aggressive_pct:.0f}%"
            )
        trip_lines.append("  " + ", ".join(parts))

    trips_block = "\n".join(trip_lines)

    return f"""You are an expert automotive diagnostics AI and insurance risk analyst.

{veh_str}

Trip history ({len(trips)} trips, showing most recent {min(len(trips), 20)}):
{trips_block}

Write the response like a professional risk report, not a generic assistant answer.
Ground every major statement in the trip metrics above.
Be decisive, concise, and practical.
Do not use vague filler such as "consider monitoring" unless you explain what to monitor and why.
Return ONLY valid JSON, with no markdown fences and no extra commentary.

Use this exact structure:

{{
  "risk_level": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
  "risk_score": <integer 0-100, higher = more risk>,
  "summary": "<2-3 sentence executive summary>",
    "urgency_level": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
    "confidence_level": "LOW" | "MEDIUM" | "HIGH",
    "confidence_reason": "<one sentence explaining confidence based on data quality/quantity>",
    "top_issues": [
        {{
            "title": "<short issue title>",
            "severity": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
            "details": "<what is wrong and why it matters>",
            "evidence": "<specific supporting telemetry or trip pattern>"
        }}
    ],
    "likely_causes": ["<cause 1>", "<cause 2>"],
    "recommended_next_actions": [
        {{
            "action": "<specific action>",
            "priority": "LOW" | "MEDIUM" | "HIGH",
            "owner": "<who should do it>",
            "timeline": "<when it should happen>"
        }}
    ]
}}

Requirements:
- include exactly 3 top issues when enough data exists; otherwise include as many as are justified
- keep the summary executive and professional
- make likely causes plausible, not speculative fantasy
- recommended actions must be operational and specific"""


@router.post("/vehicles/{vehicle_id}/analyze", response_model=AIAnalysisResponse)
async def analyze_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
):
    """
    Run an AI analysis on all available trip data for a vehicle.
    Reads the GitHub token from GITHUB_TOKEN in the .env file or environment.
    """
    # ── Resolve token from server config ──────────────────────────────────
    token = settings.GITHUB_TOKEN
    if not token:
        raise HTTPException(
            status_code=500,
            detail="GITHUB_TOKEN is not configured on the server. Add it to backend/.env.",
        )

    # ── Load vehicle & trips ───────────────────────────────────────────────
    vehicle = crud.get_vehicle(db, vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    trips = crud.get_trips(db, vehicle_id, limit=50)

    # ── Build prompt ───────────────────────────────────────────────────────
    prompt = _build_prompt(vehicle, trips)

    # ── Call GitHub Models API via httpx ──────────────────────────────────
    payload = {
        "model": _MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an expert automotive diagnostics AI and vehicle risk analyst. "
                    "Always respond with valid JSON only, no markdown code fences, and follow the requested schema exactly."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 1500,
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{_GITHUB_MODELS_BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        if resp.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"GitHub Models API error: {resp.status_code} - {resp.text}",
            )
        resp_data = resp.json()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"GitHub Models API error: {exc}",
        )

    raw_content = resp_data["choices"][0]["message"]["content"] or ""

    # Strip accidental markdown fences if the model adds them
    cleaned = raw_content.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(
            line for line in lines if not line.startswith("```")
        ).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        # Return raw text wrapped in the response schema
        return AIAnalysisResponse(
            risk_level="UNKNOWN",
            risk_score=None,
            summary=raw_content,
            urgency_level="MEDIUM",
            confidence_level="LOW",
            confidence_reason="The model returned unstructured text instead of the requested report format.",
            raw_response=raw_content,
        )

    return _normalize_report(data, raw_content)
