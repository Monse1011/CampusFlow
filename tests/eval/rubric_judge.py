"""Local LLM-as-judge evaluation metric via Google AI Studio ($0, no GCP required)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from tests.eval.metrics import _extract_response_text, evaluate_guardrails

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / ".env.local")
if os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]


def evaluate_rubric_llm(instance: dict) -> dict:
    """Local LLM-as-judge metric (1-5) via Google AI Studio free tier."""
    prompt_content = instance.get("prompt") or {}
    prompt_text = "\n".join(
        p.get("text", "") for p in (prompt_content.get("parts") or []) if isinstance(p, dict)
    )
    response_text = _extract_response_text(instance)
    ref_obj = (instance.get("reference") or {}).get("response") or {}
    ref_text = "\n".join(
        p.get("text", "") for p in (ref_obj.get("parts") or []) if isinstance(p, dict)
    )
    judge_prompt = (
        "Grade this Agentic Software Factory output from 1 to 5.\n"
        f"Prompt:\n{prompt_text}\n\n"
        f"Expected Behavior:\n{ref_text}\n\n"
        f"Observed Output:\n{response_text[:4000]}\n\n"
        'Return strict JSON: {"score": <1|2|3|4|5>, "explanation": "<concise reason>"}'
    )
    candidates = [
        os.environ.get("FACTORY_LITE_MODEL") or "",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite-preview",
        "gemini-flash-lite-latest",
    ]
    client = genai.Client()
    for model in [m for m in candidates if m]:
        try:
            out = client.models.generate_content(
                model=model,
                contents=judge_prompt,
                config={"response_mime_type": "application/json"},
            )
            parsed = json.loads(out.text)
            return {
                "score": float(parsed.get("score", 1)),
                "explanation": str(parsed.get("explanation", "")),
            }
        except Exception:
            continue
    det = evaluate_guardrails(instance)
    return {
        "score": round(1.0 + 4.0 * det["score"], 2),
        "explanation": f"Fallback deterministic rubric ({det['explanation']})",
    }


def evaluate(instance: dict) -> dict:
    """Entrypoint expected by agents-cli custom_function_file."""
    return evaluate_rubric_llm(instance)
