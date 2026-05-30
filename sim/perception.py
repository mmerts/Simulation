"""Agent'ın bir adımda gördüğü dünya kesiti (Perception).

Brain'e (kural-tabanlı veya LLM) verilen tek girdi budur; agent nesnesine
doğrudan erişim yok, böylece karar mantığı dünyadan temiz şekilde ayrışır.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class NeighborView:
    """Algı menzilindeki başka bir agent'ın görünümü."""
    id: int
    sex: str          # "M" | "F"
    age: int
    energy: float
    pos: tuple[int, int]
    distance: int
    is_adult: bool
    can_mate: bool    # şu an bu agent'la üreme koşulları uygun mu


@dataclass
class FoodView:
    pos: tuple[int, int]
    amount: float
    distance: int


@dataclass
class Perception:
    # Kendi durumu
    id: int
    sex: str
    age: int
    energy: float
    pos: tuple[int, int]
    is_adult: bool
    hungry: bool

    food_here: float                       # bulunduğu hücredeki yiyecek
    neighbors: list[NeighborView] = field(default_factory=list)
    food_cells: list[FoodView] = field(default_factory=list)
    move_options: list[tuple[int, int]] = field(default_factory=list)
    memory: list[str] = field(default_factory=list)

    # En yakın eş adayı / yiyecek (kolaylık için önceden hesaplanır)
    nearest_mate: NeighborView | None = None
    nearest_food: FoodView | None = None
