#!/usr/bin/env python3
"""Compare the pilot to an ideally switching TLV803E circuit in the S6 daylight model."""
import argparse
from pathlib import Path
import runpy

SOLAR = runpy.run_path(str(Path(__file__).resolve().parents[1] / "hagalu/tools/solar_sim.py"))
OPTIONS = [
    ("S6 pilot", {}, "#205f67"),
    ("TLV803E + ideal buffer", dict(vit=1.8, hys=.0216, i_sup=.25e-6, reset_pullup=47e6), "#ad5c27"),
    ("Same circuit + 0.5 µA load", dict(vit=1.8, hys=.0216, i_sup=.75e-6, reset_pullup=47e6), "#806398"),
]
LEVELS = (.5, .7, 1., 1.5, 2., 3., 5., 10., 20., 100.)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plot", type=Path)
    args = parser.parse_args()
    if args.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        matplotlib.rcParams["svg.hashsalt"] = "gantu-hagalu-supervisor"
        figure, axes = plt.subplots(1, 2, figsize=(8, 3.0), sharey=True, layout="constrained")
    for index, temperature in enumerate((25, 40)):
        print(f"{temperature} °C, equivalent daylight in klx:", *LEVELS)
        for label, params, color in OPTIONS:
            release = params.get("vit", SOLAR["VIT"]) + params.get("hys", SOLAR["HYS"])
            load = SOLAR["I_OFF"] + params.get("i_sup", SOLAR["I_SUP"])
            if params.get("reset_pullup"):
                load += release / params["reset_pullup"]
            # At the asymptotic start boundary, photocurrent exactly balances diode loss and load.
            diode_loss = -SOLAR["string_current"](release, 6, 0, temperature, 1.2)
            threshold = (diode_loss + load) / SOLAR["iph_of"](1, temperature)
            rates = [SOLAR["run"](light, t_c=temperature, **params)["apm"] for light in LEVELS]
            print(f"{label}, DC floor {threshold:.2f} klx:", *rates)
            if args.plot:
                axes[index].plot(LEVELS, rates, marker=".", lw=1.8, color=color, label=label)
        if args.plot:
            axes[index].set(xscale="log", xlabel="Equivalent daylight (klx)", title=f"{temperature} °C",
                            xticks=[.5, 1, 2, 5, 20, 100], xticklabels=["0.5", "1", "2", "5", "20", "100"])
            axes[index].spines[["right", "top"]].set_visible(False)
            axes[index].grid(axis="y", alpha=.2)
    if args.plot:
        axes[0].set_ylabel("Adverts/min from an empty store\n(first 10 minutes)")
        axes[1].legend(loc="lower right", fontsize=8, frameon=False)
        figure.savefig(args.plot, metadata={"Date": None})


if __name__ == "__main__":
    main()
