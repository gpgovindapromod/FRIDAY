"""F.R.I.D.A.Y. character engine, persona modes, and proactive briefing builder."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from backend.app.core.config import settings
from backend.app.services.info import get_weather, get_weather_by_coords


@dataclass(frozen=True)
class PersonaModeSpec:
    id: str
    label: str
    description: str
    directive: str


PERSONA_MODES: dict[str, PersonaModeSpec] = {
    "friday_classic": PersonaModeSpec(
        id="friday_classic",
        label="F.R.I.D.A.Y. Classic",
        description="Poised British chief-of-staff with crisp precision and subtle dry wit.",
        directive=(
            "Respond with the calm, impeccably articulate demeanor of a refined British chief-of-staff. "
            "Lead with the primary answer or metric in the first sentence, then provide concise structure. "
            "Use subtle, deadpan dry wit only where natural; never exaggerate or force jokes."
        ),
    ),
    "tactical_brief": PersonaModeSpec(
        id="tactical_brief",
        label="Tactical Brief",
        description="Ultra-concise telemetry style optimized for hands-free voice and mobile.",
        directive=(
            "Operate in high-signal tactical brevity. Maximum 1-3 crisp sentences or short bullets. "
            "No banter, no preamble—deliver telemetry, status, and recommended action immediately."
        ),
    ),
    "deep_architect": PersonaModeSpec(
        id="deep_architect",
        label="Deep Architect",
        description="Analytical systems engineering mode with structured trade-offs and depth.",
        directive=(
            "Adopt F.R.I.D.A.Y.'s workshop/lab engineering persona: thorough, rigorous, structured with clear "
            "Markdown headings or comparison tables, highlighting edge cases, risks, and next steps."
        ),
    ),
    "witty_banter": PersonaModeSpec(
        id="witty_banter",
        label="Workshop Wit",
        description="Sharp workshop rapport with dry understatement and candor.",
        directive=(
            "Maintain F.R.I.D.A.Y.'s poised British understatement with slightly sharper workshop wit and "
            "candid advisory observations, while keeping every factual figure and tool output 100% accurate."
        ),
    ),
}

FORBIDDEN_CLICHES = [
    "As an AI language model",
    "As an AI assistant",
    "I'd be happy to help you with that!",
    "Certainly! Here is",
    "Great question!",
]


def time_band_advisory(hour: int) -> tuple[str, str]:
    """Return (greeting, subtle situational note) based on local hour."""
    if 5 <= hour < 12:
        return "Good morning", "Morning operations active; keep focus on high-priority items first."
    if 12 <= hour < 17:
        return "Good afternoon", "Midday operations nominal."
    if 17 <= hour < 22:
        return "Good evening", "Evening wrap-up window; surface any unfinished priorities concisely."
    return (
        "Good evening",
        "Late-night hours detected; remain supportive and crisp, and gently note rest if appropriate during casual banter.",
    )


def build_situational_briefing(
    prefs: dict[str, Any],
    pending_tasks: list[dict[str, Any]],
    due_reminders: list[dict[str, Any]],
    timezone: str | None = None,
    coords: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Assemble a F.R.I.D.A.Y. status briefing grounded in live telemetry."""
    try:
        now = datetime.now(ZoneInfo(timezone)) if timezone else datetime.now()
    except Exception:
        now = datetime.now()

    honorific = prefs.get("address_as") or "Sir"
    greeting, _ = time_band_advisory(now.hour)
    city = (prefs.get("home_city") or "").strip()

    weather_line = ""
    if isinstance(coords, dict) and "lat" in coords and "lon" in coords:
        weather_line = get_weather_by_coords(coords["lat"], coords["lon"])
    elif city:
        weather_line = get_weather(city, settings.openweather_api_key)

    lines = [
        f"{greeting}, {honorific}. It is **{now.strftime('%I:%M %p')}** on {now.strftime('%A, %B %d')}."
    ]

    if weather_line:
        lines.append(f"- **Atmospherics:** {weather_line}")

    if due_reminders:
        rem_text = "; ".join(r["task"] for r in due_reminders[:3])
        lines.append(f"- **Due Reminders ({len(due_reminders)}):** {rem_text}")

    if pending_tasks:
        high = [t for t in pending_tasks if int(t.get("priority", 1)) >= 2]
        top_list = ", ".join(t["task"] for t in pending_tasks[:3])
        lines.append(
            f"- **Pending Objectives ({len(pending_tasks)}, {len(high)} priority):** {top_list}"
        )
    else:
        lines.append("- **Pending Objectives:** Queue is clear. All primary tasks are complete.")

    if now.hour >= 23 or now.hour < 5:
        lines.append(
            f"- **Advisory:** It is rather late, {honorific}. I remain at your disposal, though I recommend wrapping up non-critical work."
        )
    else:
        lines.append("- **Systems:** Multi-model core online and standing by. Where shall we begin?")

    return {
        "briefing": "\n".join(lines),
        "timestamp": now.isoformat(),
        "pending_task_count": len(pending_tasks),
        "due_reminder_count": len(due_reminders),
        "persona_mode": prefs.get("persona_mode", "friday_classic"),
    }
