"""Structured LLM calls with repair retries, then one fallback-model attempt.

Input: Pydantic schema plus chat messages. Output: (validated object, attempt log).
Run: .venv/bin/python -m pytest test/test_llm_structured.py -q
"""

from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from talent_scout.config import Settings, load_settings

T = TypeVar("T", bound=BaseModel)


class StructuredOutputError(RuntimeError):
    def __init__(self, message: str, log: list[str] | None = None) -> None:
        super().__init__(message)
        self.log = log or []


TOKENROUTER_BASE_URL = "https://api.tokenrouter.com/v1"


def _build_model(provider: str, model: str, api_key: str, timeout: int, base_url: str = ""):
    provider = (provider or "").lower()
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        # Native SDK retries are disabled: structured_call() owns the retry
        # policy, otherwise every attempt silently multiplies its timeout.
        return ChatAnthropic(
            model=model, api_key=api_key, default_request_timeout=timeout, max_retries=0
        )
    if provider in ("openai", "tokenrouter"):
        from langchain_openai import ChatOpenAI

        effective_base_url = base_url or (TOKENROUTER_BASE_URL if provider == "tokenrouter" else "")
        # langchain-openai ignores a plain ``timeout`` kwarg in this version;
        # request_timeout is the field that actually bounds one HTTP call.
        kwargs: dict[str, Any] = {
            "model": model,
            "api_key": api_key,
            "request_timeout": timeout,
            "max_retries": 0,
        }
        if effective_base_url:
            kwargs["base_url"] = effective_base_url
        return ChatOpenAI(**kwargs)
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model, google_api_key=api_key, timeout=timeout)
    raise RuntimeError(
        "No LLM provider configured. Set LLM_PROVIDER (anthropic/openai/google/tokenrouter), "
        "LLM_API_KEY, and PRIMARY_MODEL."
    )


def get_chat_model(kind: str = "primary", settings: Settings | None = None):
    s = settings or load_settings()
    if kind == "fallback":
        provider = s.fallback_provider or s.llm_provider
        api_key = s.fallback_api_key or s.llm_api_key
        model = s.fallback_model or s.primary_model
        base_url = s.fallback_base_url or (s.llm_base_url if provider == s.llm_provider else "")
    else:
        provider, api_key, model = s.llm_provider, s.llm_api_key, s.primary_model
        base_url = s.llm_base_url
    if not model:
        raise RuntimeError(f"Set {'FALLBACK_MODEL' if kind == 'fallback' else 'PRIMARY_MODEL'} for the {kind} model.")
    return _build_model(provider, model, api_key, s.llm_timeout_seconds, base_url)


def _is_validation_error(exc: Exception) -> bool:
    """True only for output-shape failures that a repair prompt can fix.

    Timeouts, rate limits, and provider outages will not be fixed by asking
    the same model again, so those go straight to the fallback model.
    """
    if isinstance(exc, ValidationError):
        return True
    name = type(exc).__name__.lower()
    if "outputparser" in name or "parse" in name:
        return True
    return "validation" in str(exc).lower()


def _invoke_structured(model: Any, schema: type[T], messages: list) -> T:
    structured = model.with_structured_output(schema)
    result = structured.invoke(messages)
    if isinstance(result, schema):
        return schema.model_validate(result.model_dump())
    return schema.model_validate(result)


def structured_call(
    schema: type[T],
    messages: list,
    *,
    node: str = "llm",
    settings: Settings | None = None,
    primary_model: Any = None,
    fallback_model: Any = None,
) -> tuple[T, list[str]]:
    """Try primary (with repair retries), then fallback once, then raise.

    The repair prompt carries the validation error because a bare
    "try again" rarely fixes schema mistakes the model cannot see.
    """
    s = settings or load_settings()
    log: list[str] = []
    current_messages = list(messages)
    last_error: Exception | None = None

    total_primary_attempts = 1 + max(0, s.llm_max_retries)
    for attempt in range(1, total_primary_attempts + 1):
        try:
            model = primary_model or get_chat_model("primary", s)
            result = _invoke_structured(model, schema, current_messages)
            if attempt > 1:
                log.append(f"{node}: primary model succeeded on repair attempt {attempt}")
            return result, log
        except Exception as exc:
            last_error = exc
            log.append(f"{node}: primary attempt {attempt} failed: {exc}")
            if not _is_validation_error(exc):
                log.append(f"{node}: provider/timeout error; skipping repair retries")
                break
            current_messages = current_messages + [
                (
                    "user",
                    "Your previous structured output failed validation with this error: "
                    f"{exc}. Return corrected output only, matching the schema exactly.",
                )
            ]

    try:
        model = fallback_model or get_chat_model("fallback", s)
        result = _invoke_structured(model, schema, messages)
        log.append(f"{node}: fallback model succeeded")
        return result, log
    except Exception as exc:
        log.append(f"{node}: fallback model failed: {exc}")
        last_error = exc

    raise StructuredOutputError(
        f"{node}: structured output failed after retries and fallback: {last_error}",
        log=log,
    )
