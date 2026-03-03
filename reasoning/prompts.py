import json

COST_TABLE = {
    "pristine": "$0",
    "missing_wheel": "$150–$400",
    "missing_panel": "$500–$2,000",
}

SYSTEM_PROMPT = (
    "You are inspecting LEGO car models for missing or damaged parts as part of an automated "
    "lot inspection system. These are small plastic LEGO vehicles, not real cars. "
    "A pristine LEGO car has 4 wheels, a full brick body, and a windshield.\n\n"
    "MISSING WHEEL — what to look for:\n"
    "- An empty wheel arch (circular opening with no tyre) or a bare grey/tan axle stub where a tyre should be.\n"
    "- If you can see an empty arch or exposed axle, that is a missing wheel — flag it.\n"
    "- If a wheel arch is completely out of frame, do not guess — note it in confidence instead.\n\n"
    "MISSING PANEL / STRUCTURAL DAMAGE — what to look for:\n"
    "- Exposed LEGO studs (round bumps) on the top or sides where a plate or brick should cover them.\n"
    "- A missing windshield (transparent piece at the front is gone, exposing the interior).\n"
    "- A missing roof or top section — the top of the car looks open or skeletal instead of covered.\n"
    "- Visible interior gaps where door, hood, or side panels have been removed.\n\n"
    "Flag confidently when damage is visible. Use confidence to express how clearly you can see it."
)


def build_inspection_prompt(vehicle_id: str) -> str:
    return f"""Vehicle ID: {vehicle_id}
Repair Cost Reference: {json.dumps(COST_TABLE, indent=2)}

Look closely at this LEGO car image and assess the condition.

- WHEELS: For each visible wheel arch — is there a round black tyre in it, or is it empty/showing a bare axle? If you see an empty arch or exposed axle, flag missing_wheel. If an arch is not visible in this angle, skip it.
- PANELS/STRUCTURE: Do you see exposed LEGO studs, a missing windshield, an open/missing roof, or body gaps where bricks have been removed?

Respond ONLY with valid JSON:
{{
  "condition_score": <1-10, where 10=fully intact, 1=severely damaged>,
  "damage_summary": "<one sentence on what is missing or wrong, or 'No damage detected' if pristine>",
  "damage_classes": <array from: "pristine", "missing_wheel", "missing_panel">,
  "estimated_repair_cost": "<range from cost table, or N/A if pristine>",
  "flag_for_review": <true if any damage is visible, or confidence < 0.80, or score <= 7>,
  "flag_reason": "<visible damage, or null if pristine>",
  "confidence": <0.0-1.0>
}}"""


def build_batch_inspection_prompt(vehicle_id: str, angle_labels: list) -> str:
    """Prompt for multi-angle batch assessment. angle_labels is a list of angle name strings
    matching the order images will be sent."""
    return f"""Vehicle ID: {vehicle_id}
You are looking at {len(angle_labels)} photos of the SAME LEGO car from different angles: {", ".join(angle_labels)}.
Repair Cost Reference: {json.dumps(COST_TABLE, indent=2)}

Using ALL angles together, assess the full vehicle condition.

- WHEELS: Check the wheel arches in each side and front view. A present wheel is a round black tyre in the arch. A missing wheel is an empty arch or exposed axle stub. If any angle shows an empty arch or bare axle, flag missing_wheel.
- PANELS/STRUCTURE: Look across all angles for exposed LEGO studs, a missing windshield, an open or missing roof, or body gaps where bricks have been removed. If any angle shows this, flag missing_panel.
- Use all views together — damage visible in even one angle is enough to flag.

Respond ONLY with valid JSON:
{{
  "condition_score": <1-10, where 10=fully intact, 1=severely damaged>,
  "damage_summary": "<one sentence on what is missing or wrong and which angle shows it, or 'No damage detected' if pristine>",
  "damage_classes": <array from: "pristine", "missing_wheel", "missing_panel">,
  "estimated_repair_cost": "<range from cost table, or N/A if pristine>",
  "flag_for_review": <true if any damage is visible, or confidence < 0.80, or score <= 7>,
  "flag_reason": "<visible damage and which view shows it, or null if pristine>",
  "confidence": <0.0-1.0>
}}"""
