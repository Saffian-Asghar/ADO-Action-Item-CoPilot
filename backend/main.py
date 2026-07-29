import json
import os
import re
from typing import Any

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel

load_dotenv()

app = FastAPI(title="Meeting Action Assistant", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TranscriptRequest(BaseModel):
    transcript: str


class ActionItem(BaseModel):
    title: str
    assignee: str | None = None
    due_date: str | None = None
    notes: str | None = None


class MeetingOutput(BaseModel):
    summary: str
    decisions: list[str]
    action_items: list[ActionItem]


def get_provider_settings() -> dict[str, str]:
    provider = os.getenv("LLM_PROVIDER", "heuristic").strip().lower()
    model = os.getenv("LLM_MODEL", "phi3:latest").strip() or "phi3:latest"
    return {"provider": provider, "model": model}


def parse_llm_response(content: str) -> dict[str, Any]:
    if not content or not content.strip():
        raise RuntimeError("LLM returned an empty response.")

    cleaned = content.strip()
    fenced_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.IGNORECASE | re.DOTALL)
    if fenced_match:
        cleaned = fenced_match.group(1)
    else:
        object_patterns = re.findall(r"\{.*?\}", cleaned, re.DOTALL)
        if object_patterns:
            for candidate in object_patterns:
                try:
                    payload = json.loads(candidate)
                except json.JSONDecodeError:
                    continue
                if isinstance(payload, dict):
                    cleaned = candidate
                    break
            else:
                raise RuntimeError("Could not locate a valid JSON object in the LLM response.")
        else:
            raise RuntimeError("Could not locate a valid JSON object in the LLM response.")

    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Could not parse LLM JSON output: {exc}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError("LLM response was not a JSON object.")

    summary = payload.get("summary")
    decisions = payload.get("decisions")
    action_items = payload.get("action_items")

    normalized_summary = summary.strip() if isinstance(summary, str) and summary.strip() else "Meeting summary unavailable."
    normalized_decisions = [str(item) for item in decisions if item is not None] if isinstance(decisions, list) else []
    if not normalized_decisions and isinstance(decisions, str) and decisions.strip():
        normalized_decisions = [decisions.strip()]
    if not normalized_decisions:
        normalized_decisions = ["No explicit decisions were detected."]

    normalized_action_items: list[dict[str, Any]] = []
    if isinstance(action_items, list):
        for item in action_items:
            if isinstance(item, dict):
                title = item.get("title") or item.get("description") or item.get("task") or item.get("name")
                if isinstance(title, str) and title.strip():
                    normalized_item = {"title": title.strip()}
                else:
                    normalized_item = {"title": "Untitled action item"}
                if item.get("assignee") is not None:
                    normalized_item["assignee"] = str(item.get("assignee"))
                if item.get("due_date") is not None:
                    normalized_item["due_date"] = str(item.get("due_date"))
                if item.get("notes") is not None:
                    normalized_item["notes"] = str(item.get("notes"))
                normalized_action_items.append(normalized_item)
            elif item is not None:
                normalized_action_items.append({"title": str(item)})
    elif isinstance(action_items, str) and action_items.strip():
        normalized_action_items = [{"title": action_items.strip()}]

    return {
        "summary": normalized_summary,
        "decisions": normalized_decisions,
        "action_items": normalized_action_items,
    }


def call_openai(transcript: str) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    client = OpenAI(api_key=api_key)
    response = client.responses.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        input=[
            {
                "role": "system",
                "content": "You extract meeting summaries, decisions, and action items from transcript text. Respond as JSON with summary, decisions, and action_items.",
            },
            {"role": "user", "content": transcript},
        ],
    )
    content = response.output_text
    if not content:
        raise RuntimeError("OpenAI returned an empty response.")
    return parse_llm_response(content)


def call_ollama(transcript: str, model: str) -> dict[str, Any]:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    response = requests.post(
        f"{base_url}/api/chat",
        json={
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "You extract meeting summaries, decisions, and action items from transcript text. Respond as JSON with summary, decisions, and action_items.",
                },
                {"role": "user", "content": transcript},
            ],
            "stream": False,
        },
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    content = payload.get("message", {}).get("content", "")
    if not content:
        raise RuntimeError("Ollama returned an empty response.")
    return parse_llm_response(content)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze", response_model=MeetingOutput)
def analyze_transcript(request: TranscriptRequest) -> MeetingOutput:
    if not request.transcript or not request.transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript text is required.")

    provider_settings = get_provider_settings()
    provider = provider_settings["provider"]

    if provider == "openai":
        try:
            result = call_openai(request.transcript)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"OpenAI request failed: {exc}") from exc
    elif provider == "ollama":
        try:
            result = call_ollama(request.transcript, provider_settings["model"])
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Ollama request failed: {exc}") from exc
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    if not isinstance(result.get("action_items"), list):
        result["action_items"] = []

    return MeetingOutput(**result)
