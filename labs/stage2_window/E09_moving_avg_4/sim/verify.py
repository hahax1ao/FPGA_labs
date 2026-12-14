#!/usr/bin/env python3
"""E09: moving_avg_4 automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "moving_avg_4.v"
TB_FILE = LAB_DIR / "sim" / "tb_moving_avg_4.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

RANDOM_SEED = 202609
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
    """Return (values, labels) containing >=20 directed boundary vectors + 1024 random vectors."""
    directed: list[tuple[int, str]] = [
        # Spec example sequence
        (4, "spec_ex"),
        (8, "spec_ex"),
        (12, "spec_ex"),
        (16, "spec_ex"),
        (20, "spec_ex"),
        (24, "spec_ex"),
        # Truncation / floor check (non-multiples of 4)
        (1, "floor_chk"),
        (2, "floor_chk"),
        (3, "floor_chk"),
        (1, "floor_chk"),
        # Full-scale saturation / sum bit-width overflow check (4 * 255 = 1020)
        (255, "max_ramp_1"),
        (255, "max_ramp_2"),
        (255, "max_ramp_3"),
        (255, "max_full"),
        (255, "max_hold"),
        # Step down to zero (impulse decay check)
        (0, "step_down_1"),
        (0, "step_down_2"),
        (0, "step_down_3"),
        (0, "step_down_4"),
        # Single impulse response
        (100, "impulse"),
        (0, "imp_tail_1"),
        (0, "imp_tail_2"),
        (0, "imp_tail_3"),
        (0, "imp_tail_4"),
    ]

    rng = random.Random(RANDOM_SEED)
    rand_vals = [(rng.randint(0, 255), "random") for _ in range(NUM_RANDOM)]

    combined = directed + rand_vals
    return [v for v, _ in combined], [lbl for _, lbl in combined]


def golden_model(stim: list[int]) -> list[int]:
    """Golden reference: y[n] = (x[n] + x[n-1] + x[n-2] + x[n-3]) // 4."""
    window = [0, 0, 0]
    expected: list[int] = []
    for x in stim:
        total = x + window[0] + window[1] + window[2]
        expected.append(total >> 2)
        window = [x, window[0], window[1]]
    return expected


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
    expected = golden_model(stim)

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

    mismatches: list[tuple[int, str, list[int], int, str]] = []
    has_unknown = False
    parsed_actual: list[int | None] = []

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        win = [stim[idx - k] if idx - k >= 0 else 0 for k in range(4)]
        if raw.upper() == "X":
            has_unknown = True
            parsed_actual.append(None)
            mismatches.append((idx, labels[idx], win, exp, "X"))
        else:
            val = int(raw)
            parsed_actual.append(val)
            if val != exp:
                mismatches.append((idx, labels[idx], win, exp, str(val)))

    elapsed = time.perf_counter() - t0
    num_directed = len(stim) - NUM_RANDOM

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E09 moving_avg_4 — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E09 moving_avg_4 — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<12} | {'Window [n..n-3]':<19} | {'Exp':>4} | {'Act':>4}")
    print("-" * 58)
    for idx, case, win, exp, act in mismatches[:10]:
        win_str = f"[{win[0]:3d},{win[1]:3d},{win[2]:3d},{win[3]:3d}]"
        print(f"{idx:>6} | {case:<12} | {win_str:<19} | {exp:>4d} | {act:>4}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查移位寄存器及 data_out 是否已在复位与时钟沿正确赋值。")
    else:
        actual_ints = [a for a in parsed_actual if a is not None]
        if len(actual_ints) == len(expected) and actual_ints[1:] == expected[:-1]:
            print("  - 输出整体比规格晚了 1 个时钟周期：检查是否把当前 data_in 先寄存一拍后才求和。")
        else:
            # Check for 8-bit overflow wraparound in sum
            wrap_match = 0
            for idx, a in enumerate(actual_ints):
                win = [stim[idx - k] if idx - k >= 0 else 0 for k in range(4)]
                if a == ((sum(win) & 0xFF) >> 2):
                    wrap_match += 1
            if wrap_match == len(expected):
                print("  - 求和发生 8 位溢出截断！4 个 8 位数相加最大为 1020，请先扩展到 10 位再相加和右移。")

    print(f"  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
