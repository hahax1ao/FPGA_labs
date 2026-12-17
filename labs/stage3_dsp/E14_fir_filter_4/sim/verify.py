#!/usr/bin/env python3
"""E14: fir_filter_4 automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "fir_filter_4.v"
TB_FILE = LAB_DIR / "sim" / "tb_fir_filter_4.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

COEFFS = (3, -5, 7, -2)
RANDOM_SEED = 202614
NUM_RANDOM = 1024

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[int], list[str]]:
    """Return directed tests (impulse, neg impulse, step, worst-case extremes) + 1024 random."""
    directed: list[tuple[int, str]] = [
        # 1. Positive unit impulse -> outputs H0, H1, H2, H3, 0
        (1, "imp_pos_0"),
        (0, "imp_pos_1"),
        (0, "imp_pos_2"),
        (0, "imp_pos_3"),
        (0, "imp_pos_4"),
        # 2. Negative unit impulse -> outputs -H0, -H1, -H2, -H3, 0
        (-1, "imp_neg_0"),
        (0, "imp_neg_1"),
        (0, "imp_neg_2"),
        (0, "imp_neg_3"),
        (0, "imp_neg_4"),
        # 3. DC step response (steady state = 10 * (3 - 5 + 7 - 2) = 30)
        (10, "step_10_0"),
        (10, "step_10_1"),
        (10, "step_10_2"),
        (10, "step_10_3"),
        (10, "step_10_4"),
        (0, "step_zero_0"),
        (0, "step_zero_1"),
        (0, "step_zero_2"),
        (0, "step_zero_3"),
        # 4. Worst-case sign-aligned swings & full-scale inputs
        (-128, "ext_alt_0"),
        (127, "ext_alt_1"),
        (-128, "ext_alt_2"),
        (127, "ext_alt_3"),
        (-128, "ext_alt_4"),
        (-128, "all_n128_0"),
        (-128, "all_n128_1"),
        (-128, "all_n128_2"),
        (-128, "all_n128_3"),
        (127, "all_127_0"),
        (127, "all_127_1"),
        (127, "all_127_2"),
        (127, "all_127_3"),
        (0, "flush_0"),
        (0, "flush_1"),
        (0, "flush_2"),
        (0, "flush_3"),
    ]

    rng = random.Random(RANDOM_SEED)
    rand_vals = [(rng.randint(-128, 127), "random") for _ in range(NUM_RANDOM)]

    combined = directed + rand_vals
    return [v for v, _ in combined], [lbl for _, lbl in combined]


def golden_model(stim: list[int], coeffs: tuple[int, ...] = COEFFS) -> list[int]:
    """Golden 4-tap direct-form FIR model."""
    h0, h1, h2, h3 = coeffs
    x1 = x2 = x3 = 0
    out: list[int] = []
    for x0 in stim:
        y = h0 * x0 + h1 * x1 + h2 * x2 + h3 * x3
        out.append(y)
        x3, x2, x1 = x2, x1, x0
    return out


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

    stim, labels = generate_stimulus()
    expected = golden_model(stim, COEFFS)

    STIM_FILE.write_text("\n".join(str(v) for v in stim) + "\n", encoding="utf-8")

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
    if len(raw_lines) != len(expected):
        print(
            f"{RED}{BOLD}[FAIL]{RESET} Output length mismatch: "
            f"expected {len(expected)} cycles, got {len(raw_lines)} cycles."
        )
        sys.exit(1)

    mismatches: list[tuple[int, str, int, int, str]] = []
    has_unknown = False
    parsed_actual: list[int | None] = []

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        if raw.upper() == "X":
            has_unknown = True
            parsed_actual.append(None)
            mismatches.append((idx, labels[idx], stim[idx], exp, "X"))
        else:
            val = int(raw)
            parsed_actual.append(val)
            if val != exp:
                mismatches.append((idx, labels[idx], stim[idx], exp, str(val)))

    elapsed = time.perf_counter() - t0
    num_directed = len(stim) - NUM_RANDOM

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E14 fir_filter_4 — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E14 fir_filter_4 — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<12} | {'x[n]':>5} | {'Exp y[n]':>9} | {'Act y[n]':>9}")
    print("-" * 54)
    for idx, case, x_cur, exp_y, act in mismatches[:12]:
        print(f"{idx:>6} | {case:<12} | {x_cur:>5d} | {exp_y:>9d} | {act:>9}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查 3 级历史延迟线与 data_out 是否完整复位与驱动。")
    else:
        actual_ints = [a for a in parsed_actual if a is not None]
        if len(actual_ints) == len(expected) and actual_ints[1:] == expected[:-1]:
            print("  - 输出整体比规格晚了 1 个时钟周期：检查是否把乘积或延迟线多打了一拍。")
        elif actual_ints == golden_model(stim, tuple(reversed(COEFFS))):
            print("  - 抽头系数顺序写反了！H0 应乘当前输入 x[n]，H3 应乘最老的历史采样 x[n-3]。")

    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
