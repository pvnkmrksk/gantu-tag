#!/usr/bin/env python3
"""Electrical pulse bounds for the Hanxia contact and passive GPIO2 input on Irulu."""

import argparse
from dataclasses import dataclass
import math
from pathlib import Path


# ±2% includes the chosen 1% resistors and a margin for temperature and aging.
PULL_MIN, PULL_MAX = 330_000 * .98, 330_000 * 1.02
SERIES_MIN, SERIES_MAX = 220 * .98, 220 * 1.02
OPEN_MIN = 10_000_000  # Hanxia minimum open-contact insulation
LOW, HIGH = .30, .70  # IN100 interface levels, relative to instantaneous VCC
COUNTER_TIME = 1e-3   # Both intervals must strictly exceed this duration.


@dataclass
class Bounds:
    charge_time: float
    high_after_release: float
    rearm_time: float
    low_before_next: float
    wetting_current: float
    peak_current: float


def bounds(vcc, closed, opened, cmin, cmax, leakage, contact_max):
    """Envelope for any passive input meeting the specified limits on a steady rail."""
    on_path = SERIES_MAX + contact_max
    start_low = -leakage * PULL_MAX
    start_high = vcc + leakage * on_path
    final_closed_min = (vcc - leakage * on_path) / (1 + on_path / PULL_MIN)
    # The longest charging time constant is bounded by the series path alone.
    tau_charge = on_path * cmax
    if final_closed_min <= HIGH * vcc:
        raise ValueError("closed contact cannot reach valid HIGH under the stated limits")
    charge_time = tau_charge * math.log((final_closed_min - start_low) / (final_closed_min - HIGH * vcc))
    v_at_release = final_closed_min + (start_low - final_closed_min) * math.exp(-closed / tau_charge)
    # Fastest discharge ignores current through the open contact from VCC.
    final_open_min = -leakage * PULL_MIN
    high_after_release = 0.
    if v_at_release > HIGH * vcc:
        high_after_release = PULL_MIN * cmin * math.log((v_at_release - final_open_min) /
                                                     (HIGH * vcc - final_open_min))

    # Slowest discharge uses the highest open steady voltage and longest time constant.
    parallel = 1 / (1/PULL_MAX + 1/OPEN_MIN)
    final_open_max = (vcc / OPEN_MIN + leakage) * parallel
    if final_open_max >= LOW * vcc:
        raise ValueError("open contact cannot reach valid LOW under the stated limits")
    rearm_time = PULL_MAX * cmax * math.log((start_high - final_open_max) / (LOW*vcc - final_open_max))
    wetting = (vcc - leakage * PULL_MAX) / (PULL_MAX + on_path)
    peak = (vcc - start_low) / SERIES_MIN
    return Bounds(charge_time, high_after_release, rearm_time, max(0., opened-rearm_time), wetting, peak)


def write_plot(path, rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    matplotlib.rcParams["svg.hashsalt"] = "irulu-passive-motion"
    fig, ax = plt.subplots(figsize=(7.7, 3.0), layout="constrained")
    x = list(range(len(rows)))
    for offset, attr, color, label in ((-.17, "high_after_release", "#176b64", "HIGH after contact opens"),
                                        (.17, "low_before_next", "#5899a1", "LOW before next closure")):
        bars = ax.bar([i+offset for i in x], [getattr(r, attr)*1e3 for _, r in rows],
                      width=.32, color=color, label=label)
        ax.bar_label(bars, fmt="%.2f", padding=2, fontsize=9)
    ax.axhline(1, color="#a84b28", linestyle="--", linewidth=1, label="IN100 requires >1 ms")
    ax.set(xticks=x, xticklabels=[f"{v:.2f} V" for v, _ in rows], ylabel="Minimum time (ms)",
           title="Irulu passive input on a steady rail")
    ax.margins(y=.25)
    ax.legend(loc="upper left", ncols=3, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(path, metadata={"Date": None})
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--closed-us", type=float, default=200, help="minimum uninterrupted contact closure")
    p.add_argument("--open-ms", type=float, default=25, help="minimum uninterrupted opening per cycle")
    p.add_argument("--min-nf", type=float, default=16, help="minimum effective GPIO2 capacitance")
    p.add_argument("--max-nf", type=float, default=28, help="maximum effective GPIO2 capacitance")
    p.add_argument("--leakage-ua", type=float, default=.55, help="absolute GPIO + board + probe leakage limit")
    p.add_argument("--contact-ohm", type=float, default=1000, help="maximum closed contact resistance")
    p.add_argument("--plot", type=Path, help="write the comparison plot (requires matplotlib)")
    a = p.parse_args()
    values = (a.closed_us, a.open_ms, a.min_nf, a.max_nf, a.leakage_ua, a.contact_ohm)
    if not all(math.isfinite(x) for x in values) or min(values[:3]) <= 0 or a.max_nf < a.min_nf or min(values[4:]) < 0:
        p.error("times and capacitances must be positive and ordered; leakage and contact resistance must be nonnegative")
    rows = []
    passed = True
    print("Rail | close to HIGH (µs, max) | HIGH after opening (ms, min) | open to LOW (ms, max) | "
          "LOW before next closing (ms, min) | closed/peak contact current (µA min/mA max)")
    for v in (1.10, 1.40, 1.55, 1.65):
        try:
            r = bounds(v, a.closed_us*1e-6, a.open_ms*1e-3, a.min_nf*1e-9, a.max_nf*1e-9,
                       a.leakage_ua*1e-6, a.contact_ohm)
        except ValueError as exc:
            p.exit(1, f"{v:.2f} V: {exc}\n")
        ok = min(r.high_after_release, r.low_before_next) > COUNTER_TIME and r.wetting_current >= 2e-6 and r.peak_current <= .01
        passed &= ok
        rows.append((v, r))
        print(f"{v:.2f} | {r.charge_time*1e6:.1f} | {r.high_after_release*1e3:.2f} | {r.rearm_time*1e3:.2f} | "
              f"{r.low_before_next*1e3:.2f} | {r.wetting_current*1e6:.2f}/{r.peak_current*1e3:.2f} | "
              f"{'within limits' if ok else 'outside limits'}")
    if a.plot:
        write_plot(a.plot, rows)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
