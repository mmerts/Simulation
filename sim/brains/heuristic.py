"""Kural-tabanlı karar motoru (varsayılan, hızlı, offline).

Basit bir ihtiyaç hiyerarşisi:
  1) Çok açsan ve ayağının altında yiyecek varsa → topla/ye.
  2) Açsan → en yakın yiyeceğe yürü.
  3) Tok yetişkinsen ve komşu uygun eş varsa → üre.
  4) Tok yetişkinsen → en yakın eşe doğru yürü.
  5) Aksi halde dinlen / keşfet.
Gerçek-zaman oyun döngüsü bu brain'i kullanır.
"""

from __future__ import annotations

import random

from sim.brains.base import Action, ActionType, Brain
from sim.perception import Perception


class HeuristicBrain(Brain):
    name = "heuristic"

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()

    def decide(self, p: Perception) -> Action:
        # 1) Açlık önceliği: ayağının altında yiyecek varsa hemen ye
        if p.hungry and p.food_here > 0.05:
            return Action(ActionType.GATHER, reason="acıktım, buradaki yiyeceği yiyorum")

        # 2) Açsan en yakın yiyeceğe doğru
        if p.hungry and p.nearest_food is not None:
            return Action(
                ActionType.MOVE,
                target_pos=p.nearest_food.pos,
                reason="yiyecek arıyorum",
            )

        # 3) Tok yetişkin: komşuda üreme uygunsa üre
        if p.is_adult and not p.hungry:
            mates = [n for n in p.neighbors if n.can_mate]
            adjacent = [n for n in mates if n.distance <= 1]
            if adjacent:
                partner = adjacent[0]
                return Action(
                    ActionType.REPRODUCE,
                    target_id=partner.id,
                    reason="eş yanımda, yavru yapıyoruz",
                )
            # 4) Eş varsa ona doğru yürü
            if p.nearest_mate is not None:
                return Action(
                    ActionType.SEEK_MATE,
                    target_pos=p.nearest_mate.pos,
                    reason="eş arıyorum",
                )

        # 5) İhtiyaç yoksa keşfet ya da dinlen
        if self.rng.random() < 0.65 and p.move_options:
            return Action(
                ActionType.MOVE,
                target_pos=self.rng.choice(p.move_options),
                reason="keşfe çıkıyorum",
            )
        return Action.rest("dinleniyorum")
