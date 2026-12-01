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

# Loads backend/.env
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class AIError(RuntimeError):
    """An AI problem whose message is clear and safe to show to the user."""


def _get_client() -> OpenAI:
    key = os.getenv("LLM_API_KEY")
    if not key:
        raise AIError("LLM_API_KEY is missing. Add it to backend/.env")
    return OpenAI(api_key=key, base_url=os.getenv("LLM_BASE_URL"), timeout=60)


def ask_llm(
    system: str,
    user: str,
    temperature: float = 0.2,
    max_tokens: int = 1500,
    retries: int = 2,
) -> str:
    model = os.getenv("LLM_MODEL")
    if not model:
        raise AIError("LLM_MODEL is missing. Add it to backend/.env")

    client = _get_client()
    for attempt in range(retries + 1):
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
            if not response.choices:
                raise AIError("The AI returned an empty answer. Try again.")
            return response.choices[0].message.content or ""
        except RateLimitError:
            if attempt == retries:
                raise AIError("AI rate limit reached. Wait a minute and try again.")
        except (APITimeoutError, APIConnectionError):
            if attempt == retries:
                raise AIError(
                    "Cannot reach the AI provider. Check your internet connection and try again."
                )
        except AuthenticationError:
            raise AIError(
                "The AI key was rejected. Check LLM_API_KEY in backend/.env "
                "(create a new key if needed)."
            )
        except PermissionDeniedError:
            raise AIError("The AI provider denied access for this key or model.")
        except NotFoundError:
            raise AIError(f"The AI model '{model}' was not found. Check LLM_MODEL in backend/.env.")
        except APIStatusError as e:
            if e.status_code < 500 or attempt == retries:
                raise AIError(
                    f"The AI provider returned an error (status {e.status_code}). Try again later."
                )
        time.sleep(5 * (attempt + 1))
    return ""