"""Plot one simulated day. Run from the backend/ folder:
python -m scripts.plot_day
python -m scripts.plot_day --seed 7
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write a PNG file; works without a display
import matplotlib.pyplot as plt

from app import sim


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    data = sim.simulate_day(seed=args.seed)
    fig, axes = plt.subplots(len(data), 1, figsize=(10, 3 * len(data)), sharex=True)

    for ax, (house_id, d) in zip(axes, data.items(), strict=True):
        # convert kWh per 15 min back to kW for readability
        ax.plot(sim.HOURS, d["gen_kwh"] / sim.INTERVAL_H, label="Generation (kW)")
        ax.plot(sim.HOURS, d["load_kwh"] / sim.INTERVAL_H, label="Load (kW)")
        ax.set_title(f"House {house_id}")
        ax.set_ylabel("kW")
        ax.legend(loc="upper left")
        ax.grid(alpha=0.3)
    axes[-1].set_xlabel("Hour of day")
    fig.tight_layout()

    out = Path("outputs")
    out.mkdir(exist_ok=True)
    path = out / f"day_seed{args.seed}.png"
    fig.savefig(path, dpi=120)
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
