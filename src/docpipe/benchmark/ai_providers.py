from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any
from urllib import error, parse, request


@dataclass(frozen=True, slots=True)
class BenchmarkAISettings:
    provider: str
    api_key: str
    model: str
    base_url: str
    timeout_seconds: int = 25


@dataclass(frozen=True, slots=True)
class BenchmarkAIResponse:
    provider_name: str
    model: str
    content: str
    metadata: dict[str, Any]


_BENCHMARK_PROVIDER_DEFAULTS: dict[str, dict[str, str]] = {
    "gemini": {
        "model": "gemini-3-flash-preview",
        "base_url": "https://generativelanguage.googleapis.com",
    },
    "openai": {
        "model": "gpt-4o-mini-search-preview",
        "base_url": "https://api.openai.com/v1",
    },
    "claude": {
        "model": "claude-sonnet-4-20250514",
        "base_url": "https://api.anthropic.com/v1",
    },
    "deepseek": {
        "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com",
    },
    "disabled": {
        "model": "",
        "base_url": "",
    },
}

_STATIC_PROVIDER_MODEL_CHOICES: dict[str, list[dict[str, str]]] = {
    "gemini": [
        {"name": "gemini-2.5-pro", "label": "Gemini 2.5 Pro", "group": "Estables"},
        {"name": "gemini-2.5-flash", "label": "Gemini 2.5 Flash", "group": "Estables"},
        {"name": "gemini-pro-latest", "label": "Gemini Pro Latest", "group": "Latest"},
        {"name": "gemini-flash-latest", "label": "Gemini Flash Latest", "group": "Latest"},
        {"name": "gemini-flash-lite-latest", "label": "Gemini Flash-Lite Latest", "group": "Latest"},
        {"name": "gemini-3-pro-preview", "label": "Gemini 3 Pro Preview", "group": "Preview"},
        {"name": "gemini-3-flash-preview", "label": "Gemini 3 Flash Preview", "group": "Preview"},
        {"name": "gemini-3.1-pro-preview", "label": "Gemini 3.1 Pro Preview", "group": "Preview"},
        {"name": "gemini-3.1-flash-lite-preview", "label": "Gemini 3.1 Flash Lite Preview", "group": "Preview"},
    ],
    "openai": [
        {"name": "gpt-4o-mini-search-preview", "label": "GPT-4o Mini Search Preview", "group": "Preview"},
        {"name": "gpt-4o-search-preview", "label": "GPT-4o Search Preview", "group": "Preview"},
    ],
    "claude": [
        {"name": "claude-sonnet-4-20250514", "label": "Claude Sonnet 4", "group": "Estables"},
        {"name": "claude-3-7-sonnet-latest", "label": "Claude 3.7 Sonnet", "group": "Latest"},
    ],
    "deepseek": [
        {"name": "deepseek-chat", "label": "DeepSeek Chat", "group": "Estables"},
        {"name": "deepseek-reasoner", "label": "DeepSeek Reasoner", "group": "Estables"},
    ],
}


def benchmark_provider_defaults(provider: str) -> dict[str, str]:
    normalized = _normalize_provider(provider)
    defaults = _BENCHMARK_PROVIDER_DEFAULTS.get(normalized) or _BENCHMARK_PROVIDER_DEFAULTS["disabled"]
    return dict(defaults)


def provider_supports_hosted_web_search(provider: str) -> bool:
    return _normalize_provider(provider) in {"gemini", "openai", "claude"}


def provider_model_choices(
    provider: str,
    *,
    api_key: str = "",
    base_url: str = "",
    timeout_seconds: int = 20,
) -> list[dict[str, str]]:
    normalized = _normalize_provider(provider)
    if normalized == "gemini" and api_key:
        try:
            return _list_gemini_models(
                api_key=api_key,
                base_url=base_url or benchmark_provider_defaults("gemini")["base_url"],
                timeout_seconds=timeout_seconds,
            )
        except Exception:
            return _sort_model_choices(list(_STATIC_PROVIDER_MODEL_CHOICES["gemini"]))
    return _sort_model_choices(list(_STATIC_PROVIDER_MODEL_CHOICES.get(normalized, [])))


def invoke_benchmark_ai_batch(
    *,
    settings: BenchmarkAISettings,
    system_prompt: str,
    user_payload: dict[str, Any],
) -> BenchmarkAIResponse:
    provider = _normalize_provider(settings.provider)
    if provider == "deepseek":
        return _invoke_deepseek(settings=settings, system_prompt=system_prompt, user_payload=user_payload)
    if provider == "gemini":
        return _invoke_gemini(settings=settings, system_prompt=system_prompt, user_payload=user_payload)
    if provider == "openai":
        return _invoke_openai(settings=settings, system_prompt=system_prompt, user_payload=user_payload)
    if provider == "claude":
        return _invoke_claude(settings=settings, system_prompt=system_prompt, user_payload=user_payload)
    raise RuntimeError(f"Proveedor de benchmark no soportado: {settings.provider}")


def _invoke_deepseek(
    *,
    settings: BenchmarkAISettings,
    system_prompt: str,
    user_payload: dict[str, Any],
) -> BenchmarkAIResponse:
    body = {
        "model": settings.model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": _json_text(user_payload)},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }
    payload = _post_json(
        _join_url(settings.base_url, "/chat/completions"),
        body=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.api_key}",
        },
        timeout_seconds=settings.timeout_seconds,
        provider_label="DeepSeek",
    )
    content = str(((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
    return BenchmarkAIResponse(
        provider_name="deepseek",
        model=settings.model,
        content=content,
        metadata={},
    )


def _invoke_gemini(
    *,
    settings: BenchmarkAISettings,
    system_prompt: str,
    user_payload: dict[str, Any],
) -> BenchmarkAIResponse:
    model = parse.quote(settings.model, safe="-.")
    endpoint = f"{settings.base_url.rstrip('/')}/v1beta/models/{model}:generateContent?key={parse.quote(settings.api_key)}"
    body = {
        "system_instruction": {
            "parts": [{"text": system_prompt}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": _json_text(user_payload)}],
            }
        ],
        "tools": [{"google_search": {}}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    payload = _post_json(
        endpoint,
        body=body,
        headers={"Content-Type": "application/json"},
        timeout_seconds=settings.timeout_seconds,
        provider_label="Gemini",
    )
    candidate = (payload.get("candidates") or [{}])[0]
    content_parts = ((candidate.get("content") or {}).get("parts") or [])
    content = "\n".join(str(part.get("text") or "").strip() for part in content_parts if part.get("text")).strip()
    grounding = candidate.get("groundingMetadata") or {}
    metadata = {
        "queries": list(grounding.get("webSearchQueries") or []),
        "sources": [
            {
                "title": ((chunk.get("web") or {}).get("title") or ""),
                "url": ((chunk.get("web") or {}).get("uri") or ""),
            }
            for chunk in (grounding.get("groundingChunks") or [])
            if isinstance(chunk, dict) and isinstance(chunk.get("web"), dict)
        ],
    }
    return BenchmarkAIResponse(
        provider_name="gemini",
        model=settings.model,
        content=content,
        metadata=metadata,
    )


def _invoke_openai(
    *,
    settings: BenchmarkAISettings,
    system_prompt: str,
    user_payload: dict[str, Any],
) -> BenchmarkAIResponse:
    policy = user_payload.get("policy") or {}
    country_code = _approx_country_code(str(policy.get("country_focus") or ""))
    web_tool: dict[str, Any] = {"type": "web_search"}
    if country_code:
        web_tool["user_location"] = {
            "type": "approximate",
            "country": country_code,
        }
    body = {
        "model": settings.model,
        "tools": [web_tool],
        "tool_choice": "auto",
        "include": ["web_search_call.action.sources"],
        "input": (
            f"{system_prompt}\n\n"
            "Resuelve el benchmark en el formato JSON requerido.\n\n"
            f"{_json_text(user_payload)}"
        ),
    }
    payload = _post_json(
        _join_url(settings.base_url, "/responses"),
        body=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.api_key}",
        },
        timeout_seconds=settings.timeout_seconds,
        provider_label="OpenAI",
    )
    content = str(payload.get("output_text") or "").strip()
    if not content:
        message_chunks: list[str] = []
        for item in payload.get("output") or []:
            if str(item.get("type") or "") != "message":
                continue
            for chunk in item.get("content") or []:
                text_value = chunk.get("text")
                if isinstance(text_value, str) and text_value.strip():
                    message_chunks.append(text_value.strip())
        content = "\n".join(message_chunks).strip()
    sources: list[dict[str, str]] = []
    queries: list[str] = []
    for item in payload.get("output") or []:
        if str(item.get("type") or "") != "web_search_call":
            continue
        action = item.get("action") or {}
        query = str(action.get("query") or "").strip()
        if query:
            queries.append(query)
        for source in action.get("sources") or []:
            sources.append(
                {
                    "title": str(source.get("title") or ""),
                    "url": str(source.get("url") or ""),
                }
            )
    return BenchmarkAIResponse(
        provider_name="openai",
        model=settings.model,
        content=content,
        metadata={"queries": queries, "sources": sources},
    )


def _invoke_claude(
    *,
    settings: BenchmarkAISettings,
    system_prompt: str,
    user_payload: dict[str, Any],
) -> BenchmarkAIResponse:
    body = {
        "model": settings.model,
        "max_tokens": 4096,
        "system": system_prompt,
        "messages": [{"role": "user", "content": _json_text(user_payload)}],
        "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 8}],
    }
    payload = _post_json(
        _join_url(settings.base_url, "/messages"),
        body=body,
        headers={
            "content-type": "application/json",
            "x-api-key": settings.api_key,
            "anthropic-version": "2023-06-01",
        },
        timeout_seconds=settings.timeout_seconds,
        provider_label="Claude",
    )
    content_chunks: list[str] = []
    queries: list[str] = []
    sources: list[dict[str, str]] = []
    for item in payload.get("content") or []:
        item_type = str(item.get("type") or "")
        if item_type == "text":
            text = str(item.get("text") or "").strip()
            if text:
                content_chunks.append(text)
        elif item_type == "web_search_tool_result":
            query = str(item.get("query") or "").strip()
            if query:
                queries.append(query)
            for result in item.get("results") or []:
                sources.append(
                    {
                        "title": str(result.get("title") or ""),
                        "url": str(result.get("url") or ""),
                    }
                )
    return BenchmarkAIResponse(
        provider_name="claude",
        model=settings.model,
        content="\n".join(content_chunks).strip(),
        metadata={"queries": queries, "sources": sources},
    )


def _post_json(
    endpoint: str,
    *,
    body: dict[str, Any],
    headers: dict[str, str],
    timeout_seconds: int,
    provider_label: str,
) -> dict[str, Any]:
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    attempts = 3
    backoff_seconds = 2.0
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        http_request = request.Request(
            endpoint,
            data=payload,
            headers=headers,
            method="POST",
        )
        try:
            with request.urlopen(http_request, timeout=timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:  # pragma: no cover
            detail = exc.read().decode("utf-8", errors="ignore")
            transient = exc.code in {429, 500, 502, 503, 504}
            if transient and attempt < attempts:
                time.sleep(backoff_seconds * attempt)
                last_error = RuntimeError(f"{provider_label} transient request failed with status {exc.code}: {detail}")
                continue
            raise RuntimeError(f"{provider_label} request failed with status {exc.code}: {detail}") from exc
        except error.URLError as exc:  # pragma: no cover
            if attempt < attempts:
                time.sleep(backoff_seconds * attempt)
                last_error = RuntimeError(f"{provider_label} connection failed: {exc.reason}")
                continue
            raise RuntimeError(f"{provider_label} connection failed: {exc.reason}") from exc
    if last_error is not None:  # pragma: no cover
        raise last_error
    raise RuntimeError(f"{provider_label} request failed without response")


def _json_text(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _join_url(base_url: str, suffix: str) -> str:
    return base_url.rstrip("/") + suffix


def _approx_country_code(value: str) -> str:
    normalized = value.strip().lower()
    mapping = {
        "colombia": "CO",
        "usa": "US",
        "estados unidos": "US",
        "united states": "US",
        "china": "CN",
        "méxico": "MX",
        "mexico": "MX",
        "españa": "ES",
        "espana": "ES",
        "perú": "PE",
        "peru": "PE",
        "brasil": "BR",
        "argentina": "AR",
        "chile": "CL",
    }
    return mapping.get(normalized, "")


def _normalize_provider(value: str) -> str:
    return value.strip().lower()


def _list_gemini_models(*, api_key: str, base_url: str, timeout_seconds: int) -> list[dict[str, str]]:
    endpoint = f"{base_url.rstrip('/')}/v1beta/models?key={parse.quote(api_key)}"
    req = request.Request(endpoint, headers={"Content-Type": "application/json"}, method="GET")
    with request.urlopen(req, timeout=timeout_seconds) as response:
        payload = json.loads(response.read().decode("utf-8"))
    items: list[dict[str, str]] = []
    seen: set[str] = set()
    for model in payload.get("models") or []:
        name = str(model.get("name") or "")
        if name.startswith("models/"):
            name = name.split("/", 1)[1]
        if not name.startswith("gemini"):
            continue
        lowered = name.lower()
        if any(token in lowered for token in ("image", "tts", "embedding", "aqa", "live", "audio", "robotics", "computer-use")):
            continue
        methods = {str(item) for item in (model.get("supportedGenerationMethods") or [])}
        if "generateContent" not in methods:
            continue
        if name in seen:
            continue
        seen.add(name)
        items.append(
            {
                "name": name,
                "label": str(model.get("displayName") or name),
                "group": _classify_model_group(name),
            }
        )
    return _sort_model_choices(items)


def _classify_model_group(name: str) -> str:
    lowered = name.lower()
    if "preview" in lowered or "-exp" in lowered or "experimental" in lowered:
        return "Preview"
    if "latest" in lowered:
        return "Latest"
    return "Estables"


def _sort_model_choices(models: list[dict[str, str]]) -> list[dict[str, str]]:
    group_priority = {"Estables": 0, "Latest": 1, "Preview": 2, "Experimental": 3}
    return sorted(
        models,
        key=lambda item: (
            group_priority.get(str(item.get("group") or ""), 9),
            str(item.get("name") or ""),
        ),
    )
