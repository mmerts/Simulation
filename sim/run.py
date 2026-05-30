"""CLI: batch simülasyon + görselleştirme.

Örnek:
    python -m sim.run --steps 120 --founders 4 --brain heuristic
Çıktılar: outputs/population.png, outputs/world.gif, outputs/metrics.csv
"""

from __future__ import annotations

import argparse

from sim.config import SimConfig
from sim.viz import run_and_render


def build_config(args) -> SimConfig:
    return SimConfig(
        width=args.width, height=args.height, founders=args.founders,
        seed=args.seed, reproduction_mode=args.mode, brain=args.brain,
        llm_model=args.model,
    )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Agent-tabanlı dünya simülasyonu (batch)")
    ap.add_argument("--steps", type=int, default=120)
    ap.add_argument("--founders", type=int, default=4)
    ap.add_argument("--width", type=int, default=40)
    ap.add_argument("--height", type=int, default=40)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--mode", choices=["sexual", "asexual"], default="sexual")
    ap.add_argument("--brain", choices=["heuristic", "llm"], default="heuristic")
    ap.add_argument("--model", default="claude-haiku-4-5")
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--gif-every", type=int, default=1)
    args = ap.parse_args(argv)

    config = build_config(args)
    print(f"Simülasyon başlıyor: {config.founders} kurucu, brain={config.brain}, "
          f"{args.steps} adım, {config.width}x{config.height} dünya")
    result = run_and_render(config, steps=args.steps, out_dir=args.out, gif_every=args.gif_every)
    print(f"Bitti. {result['steps']} adım sonunda nüfus: {result['final_population']}")
    print(f"  - {result['population_png']}")
    print(f"  - {result['world_gif']}")
    print(f"  - {result['metrics_csv']}")


if __name__ == "__main__":
    main()
