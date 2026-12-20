"""The AI layer: getting a Claude model, logging what every call costs, the daily spending
cap, and the local embedding model for searching past chats.

Every model call in v2 goes through `model()` here, so cost logging and the cap can't be skipped.
Tests swap in a fake model with `use_test_model()`, so they never spend money.
"""

from __future__ import annotations

import threading
from contextlib import contextmanager
from datetime import datetime, time, timedelta
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from sqlalchemy import func, select

from .config import (
    DAILY_AI_BUDGET_USD,
    EMBED_MODEL,
    MODEL_CHAT,
    MODEL_LIGHT,
    MODEL_MAIN,
    PRICES_PER_MTOK,
    SYD,
    ai_enabled,
)
from .db import SessionLocal
from .models import AiCall


class AiUnavailable(Exception):
    """No key, or today's budget is spent. The message is safe to show a member or staff."""


_test_model: BaseChatModel | None = None


@contextmanager
def use_test_model(fake: BaseChatModel):
    """Run code against a fake model (tests and evals of the plumbing). Costs nothing."""
    global _test_model
    previous, _test_model = _test_model, fake
    try:
        yield fake
    finally:
        _test_model = previous


def cost_usd(model_name: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES_PER_MTOK.get(model_name, PRICES_PER_MTOK[MODEL_MAIN])
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def spent_today() -> float:
    """Real spend today (real clock, Sydney). Sample history rows don't count."""
    start = datetime.combine(datetime.now(SYD).date(), time(0), tzinfo=SYD)
    with SessionLocal() as db:
        return float(db.scalar(select(func.coalesce(func.sum(AiCall.cost_usd), 0)).where(
            AiCall.at >= start, AiCall.at < start + timedelta(days=1), AiCall.sample.is_(False))))


class CostLogger(BaseCallbackHandler):
    """Writes one ai_calls row per model response, with real token counts from the API."""

    def __init__(self, purpose: str, model_name: str, chat_id: int | None = None):
        self.purpose, self.model_name, self.chat_id = purpose, model_name, chat_id
        self.total_cost = 0.0

    def on_llm_end(self, response, **kwargs: Any) -> None:
        for generations in response.generations:
            for gen in generations:
                usage = getattr(getattr(gen, "message", None), "usage_metadata", None) or {}
                tokens_in, tokens_out = int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))
                cost = cost_usd(self.model_name, tokens_in, tokens_out)
                self.total_cost += cost
                self._write(tokens_in, tokens_out, cost, ok=True)

    def on_llm_error(self, error: BaseException, **kwargs: Any) -> None:
        self._write(0, 0, 0.0, ok=False, error=str(error)[:500])

    def _write(self, tokens_in: int, tokens_out: int, cost: float, ok: bool, error: str | None = None) -> None:
        with SessionLocal() as db:
            db.add(AiCall(at=datetime.now(SYD), purpose=self.purpose, model=self.model_name,
                          input_tokens=tokens_in, output_tokens=tokens_out, cost_usd=cost,
                          chat_id=self.chat_id, ok=ok, error=error))
            db.commit()


def model(kind: str = "main", *, purpose: str, chat_id: int | None = None,
          max_tokens: int = 4000, effort: str | None = None) -> tuple[BaseChatModel, CostLogger]:
    """A Claude model (or the test fake) plus the logger that records its cost.
    Pass the logger as a callback: `chain.invoke(x, config={"callbacks": [logger]})`."""
    name = {"main": MODEL_MAIN, "chat": MODEL_CHAT}.get(kind, MODEL_LIGHT)
    logger = CostLogger(purpose, name if _test_model is None else "test", chat_id)
    if _test_model is not None:
        return _test_model, logger
    if not ai_enabled():
        raise AiUnavailable("The AI helper isn't switched on: no Claude API key is set.")
    if spent_today() >= DAILY_AI_BUDGET_USD:
        raise AiUnavailable("The AI helper has reached today's spending limit. A person can help instead.")
    from langchain_anthropic import ChatAnthropic

    kwargs: dict[str, Any] = {"model": name, "max_tokens": max_tokens, "max_retries": 2}
    if effort:
        kwargs["output_config"] = {"effort": effort}
    return ChatAnthropic(**kwargs), logger


# ---------------------------------------------------------------- embeddings

_embedder = None
_embed_lock = threading.Lock()


def _get_embedder():
    global _embedder
    with _embed_lock:
        if _embedder is None:
            from fastembed import TextEmbedding

            _embedder = TextEmbedding(model_name=EMBED_MODEL)
        return _embedder


def embed_passages(texts: list[str]) -> list[list[float]]:
    """Vectors for stored text (chat chunks). Runs locally; nothing leaves the machine."""
    return [v.tolist() for v in _get_embedder().passage_embed(texts)]


def embed_query(text: str) -> list[float]:
    return next(iter(_get_embedder().query_embed(text))).tolist()
