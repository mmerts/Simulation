"""Brain arayüzü ve Action şeması.

Her agent kararı bir ``Brain.decide(perception) -> Action`` çağrısıdır.
Aynı sözleşmeyi hem ``HeuristicBrain`` (hızlı, offline) hem ``LLMBrain``
(Claude) uygular — böylece motor karar kaynağından bağımsızdır.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

from sim.perception import Perception


class ActionType(str, Enum):
    MOVE = "MOVE"            # target_pos yönüne bir hücre
    GATHER = "GATHER"        # bulunduğu hücreden yiyecek topla + ye
    REST = "REST"           # bekle (düşük maliyet)
    SEEK_MATE = "SEEK_MATE"  # en yakın eşe doğru bir hücre
    REPRODUCE = "REPRODUCE"  # target_id ile üre (komşuysa)


@dataclass
class Action:
    type: ActionType
    target_pos: tuple[int, int] | None = None
    target_id: int | None = None
    reason: str = ""  # kararın kısa gerekçesi (inceleme panelinde gösterilir)

    @staticmethod
    def rest(reason: str = "bekliyor") -> "Action":
        return Action(ActionType.REST, reason=reason)


class Brain(ABC):
    """Karar motoru arayüzü."""

    name: str = "base"

    @abstractmethod
    def decide(self, perception: Perception) -> Action:
        ...
