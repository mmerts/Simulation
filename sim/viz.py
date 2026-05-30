"""Batch görselleştirme: popülasyon grafiği (PNG) ve dünya animasyonu (GIF).

İnteraktif oyundan bağımsız olarak, tez/rapor için statik kanıt üretir.
"""

from __future__ import annotations

import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import animation
from matplotlib.patches import Patch

from sim.config import SimConfig
from sim.model import World


def run_and_render(config: SimConfig, steps: int, out_dir: str = "outputs",
                   gif_every: int = 1) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    model = World(config)

    frames = []  # (step, food_copy, [(x,y,sex,age)])

    def snapshot():
        agents = [(a.pos[0], a.pos[1], a.sex, a.age) for a in model.agents]
        frames.append((model.step_count, model.food.copy(), agents))

    snapshot()
    for _ in range(steps):
        if not model.running:
            break
        model.step()
        if model.step_count % gif_every == 0:
            snapshot()

    df = model.datacollector.get_model_vars_dataframe()
    pop_png = os.path.join(out_dir, "population.png")
    _render_population(df, pop_png, config)

    gif_path = os.path.join(out_dir, "world.gif")
    _render_gif(frames, gif_path, config)

    csv_path = os.path.join(out_dir, "metrics.csv")
    df.to_csv(csv_path, index_label="step")

    return {"population_png": pop_png, "world_gif": gif_path, "metrics_csv": csv_path,
            "final_population": int(df["Population"].iloc[-1]), "steps": model.step_count}


def _render_population(df, path: str, config: SimConfig) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    t = df.index.to_numpy()
    ax.plot(t, df["Population"], color="#111", lw=2.2, label="toplam nüfus")
    births = df["Births"].diff().fillna(df["Births"]).clip(lower=0)
    deaths = df["Deaths"].diff().fillna(0).clip(lower=0)
    ax.bar(t, births, color="#2e7d32", alpha=0.5, label="doğumlar")
    ax.bar(t, -deaths, color="#c0392b", alpha=0.5, label="ölümler")
    ax.axvspan(0, 1, color="orange", alpha=0.15)
    ax.text(0.5, ax.get_ylim()[1] * 0.5, f"{config.founders} kurucu",
            fontsize=8, color="#b35900", rotation=90, va="center")
    ax.set_xlabel("adım (zaman)")
    ax.set_ylabel("birey sayısı")
    ax.set_title("Popülasyon büyümesi (ilk insandan çoğalma)")
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def _render_gif(frames, path: str, config: SimConfig) -> None:
    if not frames:
        return
    fig, ax = plt.subplots(figsize=(6, 6))

    def draw(i):
        ax.clear()
        step, food, agents = frames[i]
        ax.imshow(food.T, cmap="Greens", origin="lower",
                  vmin=0, vmax=config.food_max, extent=(0, config.width, 0, config.height))
        if agents:
            xs = [a[0] + 0.5 for a in agents]
            ys = [a[1] + 0.5 for a in agents]
            colors = ["#3b82f6" if a[2] == "M" else "#e8559b" for a in agents]
            sizes = [max(8, min(40, a[3])) * 2 for a in agents]
            ax.scatter(xs, ys, c=colors, s=sizes, edgecolors="black", linewidths=0.3)
        ax.set_title(f"Dünya — adım {step}  |  nüfus: {len(agents)}")
        ax.set_xlim(0, config.width)
        ax.set_ylim(0, config.height)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.legend(handles=[
            Patch(color="#3b82f6", label="erkek"),
            Patch(color="#e8559b", label="dişi"),
            Patch(color="#2e7d32", label="yiyecek"),
        ], loc="upper right", fontsize=7, framealpha=0.9)

    anim = animation.FuncAnimation(fig, draw, frames=len(frames), interval=120)
    anim.save(path, writer=animation.PillowWriter(fps=8))
    plt.close(fig)
