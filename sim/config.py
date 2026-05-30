"""Simülasyon yapılandırması.

Tüm ayarlanabilir parametreler tek bir dataclass'ta toplanır; hem CLI (run.py)
hem de web sunucusu (serve.py) bu yapıyı kullanır.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class SimConfig:
    # --- Dünya ---
    width: int = 40
    height: int = 40
    torus: bool = True  # kenarlar sarmal (dünya küre gibi)

    # --- Başlangıç ---
    founders: int = 4  # "ilk insanlar" — kurucu kohort sayısı
    seed: int | None = 42

    # --- Üreme ---
    # "sexual": iki yetişkin (zıt cinsiyet) eşleşir; "asexual": tek birey tomurcuklanır.
    reproduction_mode: str = "sexual"
    maturity_age: int = 14      # yetişkinlik (üreyebilme) yaşı
    fertility_max_age: int = 55  # bu yaştan sonra üreme olmaz
    repro_energy_threshold: float = 60.0  # üremek için gerekli enerji
    repro_energy_cost: float = 30.0       # üreme başına ebeveyn maliyeti
    repro_cooldown: int = 6               # iki doğum arası min adım
    child_start_energy: float = 35.0
    mutation_std: float = 0.05            # özellik mutasyon şiddeti

    # --- Yaşam / metabolizma ---
    metabolism: float = 1.6     # her adım yakılan enerji
    move_cost: float = 0.4      # hareket ek maliyeti
    max_energy: float = 120.0
    lifespan: int = 70          # beklenen ömür (adım)
    death_age_prob: float = 0.04  # ömür aşıldıktan sonra adım başına ölüm olasılığı

    # --- Kaynaklar (yiyecek) ---
    food_max: float = 1.0       # hücre başına tavan
    food_regrowth: float = 0.04  # adım başına yeniden büyüme
    food_init_density: float = 0.5  # başlangıçta ortalama doluluk
    gather_amount: float = 1.0  # bir hücreden alınabilen max yiyecek
    food_energy: float = 22.0   # 1 birim yiyeceğin enerji karşılığı

    # --- Algı ---
    vision: int = 4  # agent kaç hücre uzağı görür

    # --- Karar motoru ---
    brain: str = "heuristic"  # "heuristic" | "llm"
    llm_model: str = "claude-haiku-4-5"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SimConfig":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})
