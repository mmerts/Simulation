"""Dünya modeli (Mesa 3.x).

Grid + yenilenen yiyecek kaynağı + agent zamanlaması. Doğum ve ölümler,
iterasyon sırasında agent koleksiyonunu bozmamak için kuyruğa alınır ve
adım sonunda işlenir. Web sunucusunun çağırdığı 'tanrı' komutları da burada.
"""

from __future__ import annotations

import numpy as np
import mesa
from mesa.space import MultiGrid
from mesa.datacollection import DataCollector

from sim.agents import HumanAgent
from sim.brains import make_brain
from sim.config import SimConfig

SEXES = ("M", "F")


class World(mesa.Model):
    def __init__(self, config: SimConfig | None = None) -> None:
        config = config or SimConfig()
        super().__init__(seed=config.seed)
        self.config = config
        self.grid = MultiGrid(config.width, config.height, torus=config.torus)

        # yiyecek alanı: (width, height), 0..food_max
        self.food = (
            self.rng.random((config.width, config.height)).astype(float)
            * config.food_max
            * (config.food_init_density / 0.5)
        ).clip(0, config.food_max)

        self.brain = make_brain(config.brain, rng=self.random, model=config.llm_model)

        self.step_count = 0
        self._birth_queue: list[tuple[HumanAgent, HumanAgent | None]] = []
        self._dead: list[tuple[HumanAgent, str]] = []
        self._index: dict[int, HumanAgent] = {}

        self.births_total = 0
        self.deaths_total = 0
        self.births_this_step = 0
        self.deaths_this_step = 0
        self.last_death_reason = ""
        self.running = True

        self.datacollector = DataCollector(model_reporters={
            "Population": lambda m: len(m.agents),
            "Births": lambda m: m.births_total,
            "Deaths": lambda m: m.deaths_total,
            "AvgAge": lambda m: float(np.mean([a.age for a in m.agents])) if len(m.agents) else 0.0,
            "AvgEnergy": lambda m: float(np.mean([a.energy for a in m.agents])) if len(m.agents) else 0.0,
            "TotalFood": lambda m: float(m.food.sum()),
        })

        self._spawn_founders()
        self.datacollector.collect(self)

    # ---- kurulum ----
    def _spawn_founders(self) -> None:
        c = self.config
        for i in range(c.founders):
            sex = SEXES[i % 2]  # cinsiyet dengesi (üreme için)
            pos = (self.random.randrange(c.width), self.random.randrange(c.height))
            self._create_human(
                pos=pos, sex=sex,
                age=self.random.randint(c.maturity_age, c.maturity_age + 6),
                energy=c.max_energy * 0.8,
                genome=self._random_genome(),
            )

    def _random_genome(self) -> dict[str, float]:
        return {"vitality": self.random.random(), "wanderlust": self.random.random()}

    def _create_human(self, pos, sex, age, energy, genome, parents=None) -> HumanAgent:
        agent = HumanAgent(self, sex=sex, age=age, energy=energy, genome=genome, parents=parents)
        self.grid.place_agent(agent, pos)
        self._index[agent.unique_id] = agent
        return agent

    # ---- yardımcılar ----
    def agent_by_id(self, agent_id: int) -> HumanAgent | None:
        return self._index.get(agent_id)

    def queue_birth(self, parent1: HumanAgent, parent2: HumanAgent | None) -> None:
        self._birth_queue.append((parent1, parent2))

    def request_death(self, agent: HumanAgent, reason: str) -> None:
        self._dead.append((agent, reason))

    # ---- adım ----
    def step(self) -> None:
        self.births_this_step = 0
        self.deaths_this_step = 0

        # kaynak yeniden büyür (logistik: az olduğunda hızlı toparlar)
        c = self.config
        self.food += c.food_regrowth * c.food_max * (1.0 - self.food / c.food_max)
        np.clip(self.food, 0.0, c.food_max, out=self.food)

        self.agents.shuffle_do("step")
        self._process_births()
        self._process_deaths()

        self.step_count += 1
        self.datacollector.collect(self)
        if len(self.agents) == 0:
            self.running = False

    def _process_births(self) -> None:
        c = self.config
        for p1, p2 in self._birth_queue:
            genome = self._inherit(p1, p2)
            sex = self.random.choice(SEXES)
            pos = self._birth_pos(p1)
            child = self._create_human(
                pos=pos, sex=sex, age=0, energy=c.child_start_energy,
                genome=genome, parents=(p1.unique_id, p2.unique_id if p2 else p1.unique_id),
            )
            p1.children.append(child.unique_id)
            if p2:
                p2.children.append(child.unique_id)
            self.births_total += 1
            self.births_this_step += 1
        self._birth_queue.clear()

    def _inherit(self, p1: HumanAgent, p2: HumanAgent | None) -> dict[str, float]:
        c = self.config
        genome: dict[str, float] = {}
        keys = set(p1.genome) | (set(p2.genome) if p2 else set())
        for k in keys:
            base = (p1.genome.get(k, 0.5) + (p2.genome.get(k, 0.5) if p2 else p1.genome.get(k, 0.5))) / 2
            base += self.random.gauss(0, c.mutation_std)
            genome[k] = min(1.0, max(0.0, base))
        return genome

    def _birth_pos(self, parent: HumanAgent):
        cells = self.grid.get_neighborhood(parent.pos, moore=True, include_center=True, radius=1)
        return self.random.choice(cells)

    def _process_deaths(self) -> None:
        for agent, reason in self._dead:
            self.last_death_reason = reason
            self._remove_agent(agent)
            self.deaths_total += 1
            self.deaths_this_step += 1
        self._dead.clear()

    def _remove_agent(self, agent: HumanAgent) -> None:
        if agent.unique_id in self._index:
            if agent.pos is not None:
                self.grid.remove_agent(agent)
            self._index.pop(agent.unique_id, None)
            agent.remove()

    # ---- TANRI KOMUTLARI (web sunucusu) ----
    def god_drop_food(self, x: int, y: int, radius: int = 2, amount: float | None = None) -> None:
        amount = self.config.food_max if amount is None else amount
        for cx, cy in self._disk(x, y, radius):
            self.food[cx, cy] = min(self.config.food_max, self.food[cx, cy] + amount)

    def god_famine(self, x: int, y: int, radius: int = 4) -> None:
        for cx, cy in self._disk(x, y, radius):
            self.food[cx, cy] = 0.0

    def god_spawn(self, x: int, y: int, sex: str | None = None) -> int:
        c = self.config
        sex = sex or self.random.choice(SEXES)
        agent = self._create_human(
            pos=(x % c.width, y % c.height), sex=sex,
            age=c.maturity_age + 2, energy=c.max_energy * 0.9,
            genome=self._random_genome(),
        )
        return agent.unique_id

    def god_smite(self, agent_id: int) -> bool:
        agent = self.agent_by_id(agent_id)
        if agent is None:
            return False
        self._remove_agent(agent)
        self.deaths_total += 1
        return True

    def _disk(self, x: int, y: int, radius: int):
        c = self.config
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if dx * dx + dy * dy > radius * radius:
                    continue
                cx, cy = x + dx, y + dy
                if c.torus:
                    cx %= c.width
                    cy %= c.height
                elif not (0 <= cx < c.width and 0 <= cy < c.height):
                    continue
                yield cx, cy

    # ---- serileştirme (web) ----
    def state_dict(self) -> dict:
        c = self.config
        agents = [
            {"id": a.unique_id, "x": a.pos[0], "y": a.pos[1], "sex": a.sex,
             "age": a.age, "energy": round(a.energy, 1), "adult": a.is_adult}
            for a in self.agents
        ]
        # yiyeceği 0..9'a kuantala (kompakt aktarım)
        q = np.rint(self.food / c.food_max * 9).astype(int).clip(0, 9)
        return {
            "step": self.step_count,
            "width": c.width,
            "height": c.height,
            "population": len(self.agents),
            "births_total": self.births_total,
            "deaths_total": self.deaths_total,
            "births_step": self.births_this_step,
            "deaths_step": self.deaths_this_step,
            "agents": agents,
            "food": q.flatten(order="C").tolist(),  # x-major: idx = x*height + y
        }

    def inspect(self, agent_id: int) -> dict | None:
        a = self.agent_by_id(agent_id)
        if a is None:
            return None
        return {
            "id": a.unique_id, "sex": a.sex, "age": a.age,
            "energy": round(a.energy, 1), "adult": a.is_adult,
            "pos": list(a.pos), "genome": {k: round(v, 2) for k, v in a.genome.items()},
            "parents": a.parents, "children": a.children, "partners": list(a.partners),
            "last_action": a.last_action, "last_reason": a.last_reason,
            "memory": a.memory.recent(),
        }
