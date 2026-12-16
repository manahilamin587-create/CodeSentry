import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
)

from app.ai import metrics_store

# Loads backend/.env
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class AIError(RuntimeError):
    """An AI problem whose message is clear and safe to show to the user."""


def _get_client() -> OpenAI:
    key = os.getenv("LLM_API_KEY")
    if not key:
        raise AIError("LLM_API_KEY is missing. Add it to backend/.env")
    return OpenAI(api_key=key, base_url=os.getenv("LLM_BASE_URL"), timeout=60)


logger = logging.getLogger(__name__)


def _safe_record(
    *,
    task: str,
    model: str,
    latency_ms: float,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    outcome: str = "ok",
) -> None:
    """Best-effort telemetry write; a DB failure must never break AI calls."""
    try:
        metrics_store.record_ai_run(
            task=task,
            model=model,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            outcome=outcome,
        )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Could not record AI metrics: %s", exc)


def ask_llm(
    system: str,
    user: str,
    temperature: float = 0.2,
    max_tokens: int = 1500,
    retries: int = 2,
    task: str = "unknown",
) -> str:
    model = os.getenv("LLM_MODEL")
    if not model:
        raise AIError("LLM_MODEL is missing. Add it to backend/.env")

    client = _get_client()
    for attempt in range(retries + 1):
        started = time.perf_counter()
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            latency_ms = (time.perf_counter() - started) * 1000.0
            if not response.choices:
                _safe_record(task=task, model=model, latency_ms=latency_ms, outcome="error")
                raise AIError("The AI returned an empty answer. Try again.")
            usage = getattr(response, "usage", None)
            prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
            completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
            total_tokens = int(
                getattr(usage, "total_tokens", 0) or (prompt_tokens + completion_tokens)
            )
            _safe_record(
                task=task,
                model=model,
                latency_ms=latency_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                outcome="ok",
            )
            return response.choices[0].message.content or ""
        except RateLimitError:
            if attempt == retries:
                _safe_record(
                    task=task,
                    model=model,
                    latency_ms=(time.perf_counter() - started) * 1000.0,
                    outcome="error",
                )
                raise AIError("AI rate limit reached. Wait a minute and try again.")
        except (APITimeoutError, APIConnectionError):
            if attempt == retries:
                _safe_record(
                    task=task,
                    model=model,
                    latency_ms=(time.perf_counter() - started) * 1000.0,
                    outcome="error",
                )
                raise AIError(
                    "Cannot reach the AI provider. Check your internet connection and try again."
                )
        except AuthenticationError:
            _safe_record(
                task=task,
                model=model,
                latency_ms=(time.perf_counter() - started) * 1000.0,
                outcome="error",
            )
            raise AIError(
                "The AI key was rejected. Check LLM_API_KEY in backend/.env "
                "(create a new key if needed)."
            )
        except PermissionDeniedError:
            _safe_record(
                task=task,
                model=model,
                latency_ms=(time.perf_counter() - started) * 1000.0,
                outcome="error",
            )
            raise AIError("The AI provider denied access for this key or model.")
        except NotFoundError:
            _safe_record(
                task=task,
                model=model,
                latency_ms=(time.perf_counter() - started) * 1000.0,
                outcome="error",
            )
            raise AIError(f"The AI model '{model}' was not found. Check LLM_MODEL in backend/.env.")
        except APIStatusError as e:
            if e.status_code < 500 or attempt == retries:
                _safe_record(
                    task=task,
                    model=model,
                    latency_ms=(time.perf_counter() - started) * 1000.0,
                    outcome="error",
                )
                raise AIError(
                    f"The AI provider returned an error (status {e.status_code}). Try again later."
                )
        time.sleep(5 * (attempt + 1))
    return ""
