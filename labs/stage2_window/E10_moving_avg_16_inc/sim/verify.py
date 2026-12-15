#!/usr/bin/env python3
"""E10: moving_avg_16_inc automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "moving_avg_16_inc.v"
TB_FILE = LAB_DIR / "sim" / "tb_moving_avg_16_inc.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

WINDOW_N = 16
RANDOM_SEED = 202610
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
    """Return directed stress cases (impulse, full-scale 255x20, step-to-0x20, floor) + 1024 random."""
    directed: list[tuple[int, str]] = []

    # 1. Single impulse response (must hold 10 for exactly 16 cycles, then drop to 0 at cycle 16)
    directed.append((160, "impulse_in"))
    for i in range(1, 20):
        directed.append((0, f"imp_tail_{i:02d}"))

    # 2. Full-scale 255 saturation & intermediate peak (4080 + 255 = 4335) check
    for i in range(20):
        directed.append((255, f"max_255_{i:02d}"))

    # 3. Step down to zero (checks exact decay back to 0 without DC drift)
    for i in range(20):
        directed.append((0, f"zero_dec_{i:02d}"))

    # 4. Non-multiple-of-16 floor rounding check
    for v in [15, 1, 15, 1, 17, 31, 0, 255]:
        directed.append((v, "floor_chk"))

    rng = random.Random(RANDOM_SEED)
    rand_vals = [(rng.randint(0, 255), "random") for _ in range(NUM_RANDOM)]

    combined = directed + rand_vals
    return [v for v, _ in combined], [lbl for _, lbl in combined]


def golden_model(stim: list[int], n_taps: int = WINDOW_N) -> tuple[list[int], list[int]]:
    """Golden incremental model returning (expected_y, expected_S)."""
    delay = [0] * n_taps
    acc = 0
    expected_y: list[int] = []
    expected_s: list[int] = []
    for x in stim:
        oldest = delay[-1]
        acc = acc + x - oldest
        expected_s.append(acc)
        expected_y.append(acc >> 4)
        delay = [x] + delay[:-1]
    return expected_y, expected_s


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
    expected_y, expected_s = golden_model(stim, WINDOW_N)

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
    if len(raw_lines) != len(expected_y):
        print(
            f"{RED}{BOLD}[FAIL]{RESET} Output length mismatch: "
            f"expected {len(expected_y)} cycles, got {len(raw_lines)} cycles."
        )
        sys.exit(1)

    mismatches: list[tuple[int, str, int, int, int, int, str]] = []
    has_unknown = False
    parsed_actual: list[int | None] = []

    for idx, (raw, exp_y, exp_s) in enumerate(zip(raw_lines, expected_y, expected_s)):
        oldest = stim[idx - WINDOW_N] if idx >= WINDOW_N else 0
        if raw.upper() == "X":
            has_unknown = True
            parsed_actual.append(None)
            mismatches.append((idx, labels[idx], stim[idx], oldest, exp_s, exp_y, "X"))
        else:
            val = int(raw)
            parsed_actual.append(val)
            if val != exp_y:
                mismatches.append((idx, labels[idx], stim[idx], oldest, exp_s, exp_y, str(val)))

    elapsed = time.perf_counter() - t0
    num_directed = len(stim) - NUM_RANDOM

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E10 moving_avg_16_inc — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E10 moving_avg_16_inc — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<12} | {'x[n]':>4} | {'x[n-16]':>7} | {'S[n]':>5} | {'Exp':>4} | {'Act':>4}")
    print("-" * 64)
    for idx, case, x_cur, x_old, exp_s, exp_y, act in mismatches[:12]:
        print(f"{idx:>6} | {case:<12} | {x_cur:>4} | {x_old:>7} | {exp_s:>5} | {exp_y:>4d} | {act:>4}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查移位延迟线（全部 16 级）、累加寄存器与 data_out 是否完整复位与驱动。")
    else:
        actual_ints = [a for a in parsed_actual if a is not None]
        if len(actual_ints) == len(expected_y) and actual_ints[1:] == expected_y[:-1]:
            print("  - 输出整体比规格晚了 1 个时钟周期：检查 data_out 是用了更新前的 S[n-1] 还是当前拍的 S[n]。")
        else:
            y_15, _ = golden_model(stim, 15)
            y_17, _ = golden_model(stim, 17)
            if actual_ints == y_15:
                print("  - 延迟线深度少了 1 拍（实际减的是 x[n-15] 而非 x[n-16]）！增量式需要保存 16 拍历史值。")
            elif actual_ints == y_17:
                print("  - 延迟线深度多了 1 拍（实际减的是 x[n-17] 而非 x[n-16]）！检查延迟线末端索引。")

    print(f"  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
