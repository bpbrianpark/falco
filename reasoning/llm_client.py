import base64
import json
import os

import openai

from reasoning.prompts import SYSTEM_PROMPT, build_inspection_prompt, build_batch_inspection_prompt

# Default to OpenAI. Fall back to Anthropic if no OpenAI key is set.
_USE_ANTHROPIC = not os.environ.get("OPENAI_API_KEY") and os.environ.get("ANTHROPIC_API_KEY")

if _USE_ANTHROPIC:
    import anthropic
    _client = anthropic.Anthropic()
    print("[LLM] Using provider: anthropic")
else:
    _client = openai.OpenAI()
    print("[LLM] Using provider: openai")


def reason(frame_bytes: bytes, vehicle_id: str) -> dict:
    """
    Send a frame to the LLM and get a structured damage verdict back as a dict.

    Returns a dict with keys:
        condition_score, damage_summary, damage_classes,
        estimated_repair_cost, flag_for_review, flag_reason, confidence
    """
    image_b64 = base64.standard_b64encode(frame_bytes).decode()
    prompt_text = build_inspection_prompt(vehicle_id)

    if _USE_ANTHROPIC:
        response = _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64},
                        },
                        {"type": "text", "text": prompt_text},
                    ],
                }
            ],
        )
        raw = response.content[0].text.strip()
    else:
        response = _client.chat.completions.create(
            model="gpt-4o",
            max_tokens=1024,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                        {"type": "text", "text": prompt_text},
                    ],
                },
            ],
        )
        raw = response.choices[0].message.content.strip()

    print(f"[LLM] Raw response preview: {raw[:120]!r}")

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"[LLM] JSON parse failed: {e} — raw was: {raw!r}")
        return {
            "condition_score": 5,
            "damage_summary": "AI response could not be parsed — manual review required.",
            "damage_classes": [],
            "estimated_repair_cost": "N/A",
            "flag_for_review": True,
            "flag_reason": "LLM JSON parse failure",
            "confidence": 0.0,
        }


def reason_batch(angle_frames: list, vehicle_id: str) -> dict:
    """
    Send multiple frames (one per angle) to the LLM in a single call.

    angle_frames: list of (angle_label: str, frame_bytes: bytes)
    Returns the same verdict dict as reason().
    """
    angle_labels = [label for label, _ in angle_frames]
    prompt_text = build_batch_inspection_prompt(vehicle_id, angle_labels)

    if _USE_ANTHROPIC:
        content = []
        for label, img_bytes in angle_frames:
            img_b64 = base64.standard_b64encode(img_bytes).decode()
            content.append({"type": "text", "text": f"--- {label.upper().replace('_', ' ')} VIEW ---"})
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": "image/jpeg", "data": img_b64},
            })
        content.append({"type": "text", "text": prompt_text})

        response = _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": content}],
        )
        raw = response.content[0].text.strip()
    else:
        content = []
        for label, img_bytes in angle_frames:
            img_b64 = base64.standard_b64encode(img_bytes).decode()
            content.append({"type": "text", "text": f"--- {label.upper().replace('_', ' ')} VIEW ---"})
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}})
        content.append({"type": "text", "text": prompt_text})

        response = _client.chat.completions.create(
            model="gpt-4o",
            max_tokens=1024,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": content},
            ],
        )
        raw = response.choices[0].message.content.strip()

    print(f"[LLM] Batch response preview: {raw[:120]!r}")

    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"[LLM] Batch JSON parse failed: {e} — raw was: {raw!r}")
        return {
            "condition_score": 5,
            "damage_summary": "AI response could not be parsed — manual review required.",
            "damage_classes": [],
            "estimated_repair_cost": "N/A",
            "flag_for_review": True,
            "flag_reason": "LLM JSON parse failure",
            "confidence": 0.0,
        }
