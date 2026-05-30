"""İnsan agent'ı: algı → karar → eylem; üreme ve ölüm.

Karar verme bir ``Brain``e devredilir; bu sınıf yalnızca dünyayı algılar ve
seçilen eylemi uygular. Üreme yeni agent'ı modelin doğum kuyruğuna ekler
(iterasyon sırasında koleksiyonu değiştirmemek için).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from sim.brains.base import Action, ActionType
from sim.memory import Memory
from sim.perception import FoodView, NeighborView, Perception

if TYPE_CHECKING:
    from sim.model import World


def toroidal_delta(a: int, b: int, size: int, torus: bool) -> int:
    """a'dan b'ye (torus'ta) en kısa yönlü mesafe."""
    d = b - a
    if torus:
        if d > size // 2:
            d -= size
        elif d < -size // 2:
            d += size
    return d


class HumanAgent(mesa.Agent):
    def __init__(
        self,
        model: "World",
        sex: str,
        age: int,
        energy: float,
        genome: dict[str, float],
        parents: tuple[int, int] | None = None,
    ) -> None:
        super().__init__(model)
        self.sex = sex
        self.age = age
        self.energy = energy
        self.genome = genome
        self.parents = parents
        self.children: list[int] = []
        self.partners: set[int] = set()
        self.memory = Memory()
        self.alive = True
        self.last_birth_step = -9999
        self.last_action: str = "REST"
        self.last_reason: str = "yeni doğdu" if parents else "kurucu"

    # --- türetilmiş özellikler ---
    @property
    def cfg(self):
        return self.model.config

    @property
    def is_adult(self) -> bool:
        return self.age >= self.cfg.maturity_age

    @property
    def hungry(self) -> bool:
        return self.energy < 0.5 * self.cfg.max_energy

    @property
    def lifespan_eff(self) -> float:
        # vitality geni ömrü ±%20 etkiler (basit evrim sinyali)
        return self.cfg.lifespan * (0.8 + 0.4 * self.genome.get("vitality", 0.5))

    def _fertile(self) -> bool:
        c = self.cfg
        return (
            self.is_adult
            and self.age <= c.fertility_max_age
            and self.energy >= c.repro_energy_threshold
            and (self.model.step_count - self.last_birth_step) >= c.repro_cooldown
        )

    def _can_mate_with(self, other: "HumanAgent") -> bool:
        if self.cfg.reproduction_mode != "sexual":
            return False
        if not (self._fertile() and other._fertile()):
            return False
        return self.sex != other.sex

    # --- algı ---
    def perceive(self) -> Perception:
        model = self.model
        grid = model.grid
        cfg = self.cfg
        x, y = self.pos

        cells = grid.get_neighborhood(self.pos, moore=True, include_center=False, radius=cfg.vision)
        food_cells: list[FoodView] = []
        for cx, cy in cells:
            amt = float(model.food[cx, cy])
            if amt > 0.05:
                dist = max(
                    abs(toroidal_delta(x, cx, cfg.width, cfg.torus)),
                    abs(toroidal_delta(y, cy, cfg.height, cfg.torus)),
                )
                food_cells.append(FoodView((cx, cy), amt, dist))

        neighbors: list[NeighborView] = []
        for other in grid.get_cell_list_contents(cells):
            if other is self or not getattr(other, "alive", False):
                continue
            ox, oy = other.pos
            dist = max(
                abs(toroidal_delta(x, ox, cfg.width, cfg.torus)),
                abs(toroidal_delta(y, oy, cfg.height, cfg.torus)),
            )
            neighbors.append(NeighborView(
                id=other.unique_id, sex=other.sex, age=other.age, energy=other.energy,
                pos=(ox, oy), distance=dist, is_adult=other.is_adult,
                can_mate=self._can_mate_with(other),
            ))

        move_options = grid.get_neighborhood(self.pos, moore=True, include_center=False, radius=1)

        nearest_food = min(food_cells, key=lambda f: f.distance, default=None)
        mates = [n for n in neighbors if n.can_mate]
        nearest_mate = min(mates, key=lambda n: n.distance, default=None)

        return Perception(
            id=self.unique_id, sex=self.sex, age=self.age, energy=self.energy,
            pos=(x, y), is_adult=self.is_adult, hungry=self.hungry,
            food_here=float(model.food[x, y]), neighbors=neighbors,
            food_cells=food_cells, move_options=list(move_options),
            memory=self.memory.recent(), nearest_mate=nearest_mate, nearest_food=nearest_food,
        )

    # --- bir adım ---
    def step(self) -> None:
        if not self.alive:
            return
        cfg = self.cfg
        self.age += 1
        self.energy -= cfg.metabolism

        # ölüm: açlık ya da yaşlılık
        if self.energy <= 0:
            return self._die("açlık")
        if self.age > self.lifespan_eff and self.model.random.random() < cfg.death_age_prob:
            return self._die("yaşlılık")

        # aseksüel mod: tomurcuklanma (hücre bölünmesi gibi)
        if cfg.reproduction_mode == "asexual" and self._fertile():
            if self.model.random.random() < 0.5:
                self._spawn_child(partner=None)
                return

        action = self.model.brain.decide(self.perceive())
        self.act(action)

    # --- eylemi uygula ---
    def act(self, action: Action) -> None:
        self.last_action = action.type.value
        self.last_reason = action.reason
        if action.type is ActionType.GATHER:
            self._gather()
        elif action.type in (ActionType.MOVE, ActionType.SEEK_MATE):
            if action.target_pos is not None:
                self._step_toward(action.target_pos)
        elif action.type is ActionType.REPRODUCE:
            self._try_reproduce(action.target_id)
        # REST: hiçbir şey yapma (metabolizma zaten düşüldü)

    def _gather(self) -> None:
        x, y = self.pos
        avail = float(self.model.food[x, y])
        take = min(avail, self.cfg.gather_amount)
        if take <= 0:
            return
        self.model.food[x, y] = avail - take
        self.energy = min(self.cfg.max_energy, self.energy + take * self.cfg.food_energy)
        self.memory.add(self.model.step_count, f"{take:.1f} yiyecek yedim")

    def _step_toward(self, target: tuple[int, int]) -> None:
        cfg = self.cfg
        x, y = self.pos
        tx, ty = target
        sx = _sign(toroidal_delta(x, tx, cfg.width, cfg.torus))
        sy = _sign(toroidal_delta(y, ty, cfg.height, cfg.torus))
        self._move_by(sx, sy)

    def _move_by(self, sx: int, sy: int) -> None:
        if sx == 0 and sy == 0:
            return
        cfg = self.cfg
        x, y = self.pos
        nx, ny = x + sx, y + sy
        if cfg.torus:
            nx %= cfg.width
            ny %= cfg.height
        else:
            nx = max(0, min(cfg.width - 1, nx))
            ny = max(0, min(cfg.height - 1, ny))
        self.model.grid.move_agent(self, (nx, ny))
        self.energy -= cfg.move_cost

    def _try_reproduce(self, target_id: int | None) -> None:
        if not self._fertile() or target_id is None:
            return
        partner = self.model.agent_by_id(target_id)
        if partner is None or not partner.alive or not self._can_mate_with(partner):
            return
        # komşuluk kontrolü
        px, py = partner.pos
        x, y = self.pos
        if max(abs(toroidal_delta(x, px, self.cfg.width, self.cfg.torus)),
               abs(toroidal_delta(y, py, self.cfg.height, self.cfg.torus))) > 1:
            return
        self._spawn_child(partner=partner)

    def _spawn_child(self, partner: "HumanAgent | None") -> None:
        cfg = self.cfg
        self.energy -= cfg.repro_energy_cost
        self.last_birth_step = self.model.step_count
        if partner is not None:
            partner.energy -= cfg.repro_energy_cost
            partner.last_birth_step = self.model.step_count
            self.partners.add(partner.unique_id)
            partner.partners.add(self.unique_id)
        self.model.queue_birth(self, partner)
        who = f"{partner.unique_id} ile" if partner else "tek başıma"
        self.memory.add(self.model.step_count, f"{who} yavru yaptım")

    def _die(self, reason: str) -> None:
        self.alive = False
        self.last_action = "DIE"
        self.last_reason = reason
        self.model.request_death(self, reason)


def _sign(v: int) -> int:
    return (v > 0) - (v < 0)
