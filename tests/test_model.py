"""Çekirdek model davranış testleri."""

from __future__ import annotations

import numpy as np
import pytest

from sim.config import SimConfig
from sim.model import World


def run(steps: int, **cfg) -> World:
    m = World(SimConfig(**cfg))
    for _ in range(steps):
        if not m.running:
            break
        m.step()
    return m


def test_founders_created():
    m = World(SimConfig(founders=5, seed=1))
    assert len(m.agents) == 5
    # cinsiyet dengesi: hem erkek hem dişi var
    sexes = {a.sex for a in m.agents}
    assert sexes == {"M", "F"}


def test_population_grows_from_few():
    m = run(120, founders=6, seed=1)
    # üreme gerçekleşmiş ve nüfus başlangıçtan büyümüş olmalı
    assert m.births_total > 0
    assert len(m.agents) > 6


def test_reproduction_creates_child_with_parents():
    m = run(60, founders=8, seed=3)
    children = [a for a in m.agents if a.parents is not None and a.age < 60]
    assert children, "en az bir çocuk doğmuş olmalı"
    assert all(c.energy <= m.config.max_energy for c in m.agents)


def test_starvation_kills():
    # yiyecek yok + yüksek metabolizma → açlıktan ölüm
    m = run(80, founders=6, seed=2, food_init_density=0.0,
            food_regrowth=0.0, metabolism=8.0)
    assert m.deaths_total > 0


def test_determinism_same_seed():
    a = run(50, founders=6, seed=7)
    b = run(50, founders=6, seed=7)
    assert a.births_total == b.births_total
    assert a.deaths_total == b.deaths_total
    assert len(a.agents) == len(b.agents)


def test_asexual_mode_grows_from_single_founder():
    m = run(60, founders=1, seed=4, reproduction_mode="asexual")
    assert m.births_total > 0  # tek kurucudan tomurcuklanma


def test_god_commands():
    m = World(SimConfig(founders=4, seed=1))
    before = len(m.agents)
    sid = m.god_spawn(5, 5)
    assert len(m.agents) == before + 1
    assert m.god_smite(sid) is True
    assert m.agent_by_id(sid) is None
    # kıtlık bir bölgeyi sıfırlar
    m.god_drop_food(10, 10, radius=2)
    assert m.food[10, 10] > 0
    m.god_famine(10, 10, radius=2)
    assert m.food[10, 10] == 0.0


def test_state_dict_shape():
    m = World(SimConfig(width=20, height=15, founders=3, seed=1))
    st = m.state_dict()
    assert st["width"] == 20 and st["height"] == 15
    assert len(st["food"]) == 20 * 15
    assert len(st["agents"]) == 3


def test_inspect_returns_details():
    m = World(SimConfig(founders=3, seed=1))
    aid = m.agents[0].unique_id
    d = m.inspect(aid)
    assert d["id"] == aid
    assert "memory" in d and "genome" in d
    assert m.inspect(999999) is None
