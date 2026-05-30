"""Karar motorları (brain'ler)."""

from __future__ import annotations

import random

from sim.brains.base import Action, ActionType, Brain
from sim.brains.heuristic import HeuristicBrain


def make_brain(kind: str, *, rng: random.Random | None = None, model: str = "claude-haiku-4-5") -> Brain:
    """İsimden brain üret. LLM import'u yalnızca gerektiğinde yapılır."""
    if kind == "heuristic":
        return HeuristicBrain(rng=rng)
    if kind == "llm":
        from sim.brains.llm import LLMBrain
        return LLMBrain(model=model)
    raise ValueError(f"bilinmeyen brain: {kind!r}")


__all__ = ["Action", "ActionType", "Brain", "HeuristicBrain", "make_brain"]
