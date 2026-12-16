#!/usr/bin/env python3
"""E13: sliding_energy_detect automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "sliding_energy_detect.v"
TB_FILE = LAB_DIR / "sim" / "tb_sliding_energy_detect.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

WINDOW_N = 8
RANDOM_SEED = 202613
NUM_RANDOM = 1024

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[int], list[int], list[str]]:
    """Return (data_in_list, threshold_list, labels)."""
    directed: list[tuple[int, int, str]] = []

    # 1. Single negative impulse (-10 -> energy=100) + exact threshold boundary checks
    directed.append((-10, 100, "imp_eq_thr"))
    directed.append((0, 99, "imp_gt_thr"))
    directed.append((0, 100, "imp_eq_thr"))
    directed.append((0, 101, "imp_lt_thr"))
    directed.append((0, 0, "imp_thr_0"))
    directed.append((0, 100, "imp_hold_5"))
    directed.append((0, 100, "imp_hold_6"))
    directed.append((0, 100, "imp_hold_7"))
    # Cycle 8: -10 leaves the 8-point window -> energy drops to 0
    directed.append((0, 100, "imp_drop_0"))
    directed.append((0, 0, "zero_eq_0"))
    directed.append((0, 1, "zero_lt_1"))

    # 2. Full-scale -128 stress (12 cycles): peak E = 8 * 16384 = 131072, intermediate = 147456
    for i in range(12):
        thr = 131072 if i >= 7 else 65536
        directed.append((-128, thr, f"peak_n128_{i:02d}"))

    # 3. Step down to zero (12 cycles): verifies exact decay back to 0 without DC drift
    for i in range(12):
        directed.append((0, 16384, f"decay_0_{i:02d}"))

    # 4. Mixed signed values
    for v, t in [
        (3, 9),
        (-4, 25),
        (5, 51),
        (-6, 86),
        (127, 16215),
        (-127, 32345),
        (1, 32345),
        (-1, 32346),
        (0, 32337),
        (0, 32321),
    ]:
        directed.append((v, t, "mixed_chk"))

    rng = random.Random(RANDOM_SEED)
    for _ in range(NUM_RANDOM):
        x = rng.randint(-128, 127)
        # Choose threshold mostly in active energy range so detect_out toggles frequently
        thr = rng.choice([0, 131072, rng.randint(1000, 90000)])
        directed.append((x, thr, "random"))

    xs = [a for a, _, _ in directed]
    thrs = [b for _, b, _ in directed]
    lbls = [c for _, _, c in directed]
    return xs, thrs, lbls


def golden_model(
    xs: list[int], thrs: list[int], n_taps: int = WINDOW_N
) -> tuple[list[int], list[int]]:
    """Golden 8-point sliding window energy detector."""
    delay_p = [0] * n_taps
    acc = 0
    exp_e: list[int] = []
    exp_d: list[int] = []
    for x, thr in zip(xs, thrs):
        p_cur = x * x
        p_old = delay_p[-1]
        acc = acc + p_cur - p_old
        exp_e.append(acc)
        exp_d.append(1 if acc >= thr else 0)
        delay_p = [p_cur] + delay_p[:-1]
    return exp_e, exp_d


def run_cmd(cmd: list[str], step_name: str) -> None:
    proc = subprocess.run(
        cmd,
        cwd=LAB_DIR,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(f"{RED}{BOLD}[FAIL]{RESET} {step_name} failed (exit code {proc.returncode}):")
        if proc.stdout.strip():
            print(proc.stdout.rstrip())
        if proc.stderr.strip():
            print(proc.stderr.rstrip())
        sys.exit(1)
    if proc.stderr.strip():
        print(f"{YELLOW}[WARN]{RESET} {step_name} warnings:")
        print(proc.stderr.rstrip())


def main() -> None:
    t0 = time.perf_counter()
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    xs, thrs, labels = generate_stimulus()
    exp_e, exp_d = golden_model(xs, thrs, WINDOW_N)

    STIM_FILE.write_text(
        "\n".join(f"{x} {t}" for x, t in zip(xs, thrs)) + "\n",
        encoding="utf-8",
    )

    run_cmd(
        [
            "iverilog",
            "-g2012",
            "-Wall",
            "-o",
            str(VVP_FILE),
            str(RTL_FILE),
            str(TB_FILE),
        ],
        "Compile (iverilog)",
    )
    run_cmd(["vvp", str(VVP_FILE)], "Simulate (vvp)")

    if not OUT_FILE.exists():
        print(f"{RED}{BOLD}[FAIL]{RESET} Simulation did not produce {OUT_FILE}")
        sys.exit(1)

    raw_lines = [line.strip() for line in OUT_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(raw_lines) != len(exp_e):
        print(
            f"{RED}{BOLD}[FAIL]{RESET} Output length mismatch: "
            f"expected {len(exp_e)} cycles, got {len(raw_lines)} cycles."
        )
        sys.exit(1)

    mismatches: list[tuple[int, str, int, int, int, int, str, str]] = []
    has_unknown = False
    act_e_list: list[int | None] = []
    act_d_list: list[int | None] = []

    for idx, (raw, ee, ed) in enumerate(zip(raw_lines, exp_e, exp_d)):
        parts = raw.split()
        if len(parts) != 2 or "X" in parts[0].upper() or "X" in parts[1].upper():
            has_unknown = True
            act_e_list.append(None)
            act_d_list.append(None)
            mismatches.append((idx, labels[idx], xs[idx], thrs[idx], ee, ed, "X", "X"))
        else:
            ae, ad = int(parts[0]), int(parts[1])
            act_e_list.append(ae)
            act_d_list.append(ad)
            if ae != ee or ad != ed:
                mismatches.append((idx, labels[idx], xs[idx], thrs[idx], ee, ed, str(ae), str(ad)))

    elapsed = time.perf_counter() - t0
    num_directed = len(xs) - NUM_RANDOM

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E13 sliding_energy_detect — "
            f"{len(xs)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E13 sliding_energy_detect — "
        f"{len(mismatches)} / {len(xs)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(
        f"{'Cycle':>6} | {'Case':<13} | {'x[n]':>5} | {'Thr':>7} | "
        f"{'Exp E':>7} | {'Act E':>7} | {'Exp D':>5} | {'Act D':>5}"
    )
    print("-" * 76)
    for idx, case, x_cur, thr, ee, ed, ae, ad in mismatches[:12]:
        print(
            f"{idx:>6} | {case:<13} | {x_cur:>5d} | {thr:>7d} | "
            f"{ee:>7d} | {ae:>7} | {ed:>5d} | {ad:>5}"
        )

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查延迟线、能量寄存器、energy_out 与 detect_out 是否全部复位。")
    else:
        ae_ints = [a for a in act_e_list if a is not None]
        ad_ints = [a for a in act_d_list if a is not None]
        if ae_ints == exp_e:
            # Energy is right, only detect_out is wrong
            prev_e = [0] + exp_e[:-1]
            if ad_ints == [1 if pe >= t else 0 for pe, t in zip(prev_e, thrs)]:
                print("  - energy_out 完全正确，但 detect_out 比较的是上一拍的旧能量 E[n-1]！请用组合 next_energy 与 threshold 比较后再寄存输出。")
            elif ad_ints == [1 if e > t else 0 for e, t in zip(exp_e, thrs)]:
                print("  - energy_out 完全正确，但 detect_out 用了 `>` 而不是 `>=`（相等时应输出 1）。")
        elif len(ae_ints) == len(exp_e) and ae_ints[1:] == exp_e[:-1]:
            print("  - energy_out 整体比规格晚了 1 个时钟周期：检查是否多打了一拍寄存器。")
        else:
            e7, _ = golden_model(xs, thrs, 7)
            e9, _ = golden_model(xs, thrs, 9)
            if ae_ints == e7:
                print("  - 延迟线深度少了 1 拍（实际减的是 p[n-7] 而非 p[n-8]）。")
            elif ae_ints == e9:
                print("  - 延迟线深度多了 1 拍（实际减的是 p[n-9] 而非 p[n-8]）。")

    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
