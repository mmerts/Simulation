"""Agent-tabanlı dünya simülasyonu.

İlk küçük insan kohortundan başlayıp üreme ve ölümle adım adım çoğalan,
agent'ların bir ``Brain`` (kural-tabanlı veya LLM) ile karar verdiği bir model.
"""

from sim.config import SimConfig
from sim.model import World

__all__ = ["SimConfig", "World"]
