from __future__ import annotations

from functools import lru_cache
from typing import Optional

from groq import Groq

from app.config import settings


@lru_cache(maxsize=1)
def get_groq_client() -> Groq:
    return Groq(api_key=settings.groq_api_key)


def chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float = 0.2,
    response_format: Optional[dict] = None,
) -> str:
    client = get_groq_client()
    kwargs: dict = {
        "model": settings.groq_model,
        "messages": messages,
        "temperature": temperature,
    }
    if response_format is not None:
        kwargs["response_format"] = response_format

    response = client.chat.completions.create(**kwargs)
    return response.choices[0].message.content or ""
