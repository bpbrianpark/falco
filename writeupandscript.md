# FALCO — Writeup & Demo Script

---

## Writeup

Vehicle condition reporting is a clipboard process. One operator walks a lot, eyeballs each car, writes a report from scratch. It's slow, inconsistent, and produces documentation that's only as good as the inspector's attention that day. I rebuilt it as an AI-native system.

**What this looks like in production**

The end state is a small autonomous rover — Roomba form-factor — that patrols the lot on a fixed schedule. The operator manually drives it through the lot once to record the route; on every run after that, it replays that path without intervention. Each parking slot has a small printed fiducial marker. When the rover's camera reads a marker, it knows exactly which vehicle it's looking at and when to stop and capture. No GPS, no manual entry, no operator walking the lot.

The demo replaces the rover with a phone camera. The `patrol.py` script drives the same capture loop — cycling through vehicle IDs, prompting for right side, front, and left side shots, then firing the batch to the backend. The backend code is identical in both cases. The only difference is what's on the other end of the API.

**What the human can now do**

A single operator oversees an entire lot inspection from a desk. Every vehicle is documented automatically: three-angle image set, structured damage assessment, confidence score, and estimated repair cost — all generated without the operator touching a camera. They review flags and make decisions. They never write a report from scratch.

**What AI is responsible for**

The system owns the full inspection pipeline: filtering unusable frames through a quality gate (brightness, blur, and resolution checks), then sending all three angles of each vehicle to a multimodal LLM in a single call. The model cross-references the views and returns a structured verdict — damage class, condition score from 1–10, estimated repair cost, and a confidence value. When confidence is high and the score is clean, the system files the report automatically and moves on. It surfaces only genuine ambiguity to the human.

**Where AI must stop**

The one decision that must remain human: whether detected damage is real and chargeable.

The AI never finalizes a damage report. Every flag requires an explicit human action — confirm, dismiss, request a re-scan, or append a note. This is a hard constraint, not a UX choice. In any real-world deployment — fleet management, rental returns, lease-end inspections — a finalized damage report carries legal and financial consequences. An AI verdict alone cannot carry that accountability. The human's decision is the boundary, and the system is designed so that boundary cannot be bypassed.

**What breaks first at scale**

Lighting variance breaks the quality gate first. Fixed brightness thresholds that work in a controlled environment fail across outdoor lots in direct sun or dim indoor depots. The mitigation is adaptive per-session calibration: on startup, the rover captures a short burst and sets lot-specific thresholds dynamically rather than relying on hardcoded values.

The second failure is LLM hallucination on novel damage types — hail patterning, unusual dents — where the model produces a confident but wrong verdict. The mitigation is a self-agreement cross-check: after the primary verdict, a second prompt asks the model to rate how well the description matches the image. If the agreement score diverges from the stated confidence by more than 0.2, the report is demoted to the flag queue regardless of the original score.

The same pattern — quality gate, AI reasoning, explicit human decision point — applies anywhere high-volume judgment calls are currently made by people reading documents. The domain changes. The architecture doesn't.

---

## Demo Script

**Total time: ~2:30**
**Format: screen share of dashboard + stop-motion clip**

---

### Setup (before you start)

- Backend running: `uvicorn main:app --reload --host 0.0.0.0 --port 8000`
- Frontend running: `cd frontend && npm run dev` → open at `http://localhost:5173`
- Dashboard open with **0 flags** (clear the DB or use a fresh one)
- Stop-motion clip ready to play in a separate window
- `patrol.py` ready to run but not yet started
- WebSocket status dot showing green/live in top nav
- At least 2 LEGO cars staged: one with a wheel removed, one pristine

---

### [0:00 – 0:20] The problem, in two seconds

> *Play the 2-second stop-motion clip.*

"That's a lot inspector going through 7 vehicles. In real life that's 30–40 minutes of one person's time, and the output is a handwritten sheet that lives in a binder somewhere. This is what I replaced."

---

### [0:20 – 0:50] Set up the production context

> *Stay on the dashboard — empty, stats all at zero, green LIVE dot in the nav.*

"Before I show the demo, let me explain what this is actually for."

"In production, this is an autonomous rover — think Roomba — that patrols a vehicle lot on a schedule. You drive it through the lot once to record the route. After that it runs on its own. Each parking slot has a small printed marker, like a QR code. When the rover sees the marker it knows which vehicle it's looking at and captures three angles automatically — right side, front, left side."

"What you're looking at is the admin dashboard for that system. The rover feeds into this in real time."

"For the demo, a phone is simulating the rover. Same pipeline, same backend, same dashboard. The only difference is I'm holding the camera instead of a robot."

---

### [0:50 – 1:10] Start the patrol

> *Switch to terminal. Run `python patrol.py`.*

"I'm starting the patrol script now. It's going to auto-cycle through vehicle IDs and prompt for each angle. I'll point the camera at the LEGO car for the right side shot, then swing around for the front, then the left side."

> *Capture all three angles for the first vehicle.*

"After the third shot it sends all three images to the AI simultaneously — not one at a time — so it can cross-reference the angles for a complete assessment. One API call, three views, one verdict."

---

### [1:10 – 1:45] Watch the pipeline run

> *Wait for the flag to appear. Narrate while processing.*

"While it's processing: the backend first ran a quality gate on each frame — checking brightness, blur, and resolution. Frames that don't pass get rejected before they ever reach the model. That's important at scale — you don't want to pay for AI reasoning on a dark or shaky image."

> *Flag card slides onto the dashboard.*

"There it is."

> *Walk through the card:*
- "The image on the left — that's the frame the AI was looking at."
- "Condition score: 3 out of 10. That's a bad vehicle."
- "Damage summary in plain language — the model is telling you exactly what it found and where."
- "Estimated repair cost — pulled from a cost table keyed to the damage class."
- "Confidence score — how certain the model is. Anything below 75% gets flagged automatically, even if it didn't find obvious damage."

"The system didn't just flag it — it told you what's wrong and roughly what it costs to fix."

---

### [1:45 – 2:10] Make a decision

> *Click Confirm on the flag.*

"The operator confirms. Pending goes down, confirmed goes up. That action is logged with a timestamp and the operator ID. The AI wrote the report; the human signed off on it. That accountability boundary is intentional — in a real deployment a damage report has legal and financial weight. The AI can't own that."

> *Dismiss a second flag if one is available.*

"If it's a false positive — bad lighting, a shadow — you dismiss it. That dismissal is logged. Over time it tells you where the model needs improvement."

> *Switch to Passed Inspections tab.*

"Vehicles that cleared all thresholds — high confidence, good score — never get flagged at all. They go straight to this tab. The operator only sees what actually needs a decision."

---

### [2:10 – 2:30] Close

"The pipeline is: quality gate → multi-angle AI assessment → human decision. That's it."

"In production the operator doesn't walk the lot. The rover runs the route overnight, the flags are waiting in the morning, and the operator works the queue. The same structure — automated triage, explicit human sign-off — applies anywhere people are currently making high-volume judgment calls from documents. The vehicles are just the demo."

---

## What to have ready

| Thing | State |
|---|---|
| Backend | Running on port 8000 |
| Frontend dev server | Running on port 5173 |
| Database | Fresh (0 flags) |
| Stop-motion clip | Queued in separate window |
| `patrol.py` command | Typed in terminal, not yet run |
| WebSocket | Connected (green dot visible) |
| LEGO cars | At least one damaged (missing wheel), one pristine |

**If something goes wrong:** The dashboard still shows all flag data without a live backend — pre-populate it with a few flags and walk through the card UI manually.
