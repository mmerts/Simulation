"""Agent başına kısa olay belleği.

Son N olayı saklar (LLM brain'e bağlam, inceleme panelinde gösterim için).
"""

from __future__ import annotations

from collections import deque


class Memory:
    def __init__(self, capacity: int = 8) -> None:
        self._events: deque[str] = deque(maxlen=capacity)

    def add(self, step: int, text: str) -> None:
        self._events.append(f"[t{step}] {text}")

    def recent(self) -> list[str]:
        return list(self._events)

    def __len__(self) -> int:
        return len(self._events)
