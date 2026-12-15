#!/usr/bin/env python3
"""E12: signal_energy_acc automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "signal_energy_acc.v"
TB_FILE = LAB_DIR / "sim" / "tb_signal_energy_acc.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

RANDOM_SEED = 202612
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
    """Return directed corner cases + 1024 random signed 8-bit samples."""
    directed: list[tuple[int, str]] = [
        # Spec example sequence
        (0, "spec_0"),
        (3, "spec_3"),
        (-4, "spec_n4"),
        (-128, "spec_n128"),
        (127, "spec_127"),
        # Small sign check (-1 vs +1)
        (-1, "neg_one"),
        (1, "pos_one"),
        (-1, "neg_one"),
        (-2, "neg_two"),
        (0, "zero_hold"),
        (0, "zero_hold"),
    ]

    # 20 consecutive -128 peak stress test (each adds 16384)
    for i in range(20):
        directed.append((-128, f"peak_n128_{i:02d}"))

    # 10 consecutive +127 stress test (each adds 16129)
    for i in range(10):
        directed.append((127, f"peak_127_{i:02d}"))

    # Alternating swings
    for v in [-127, 127, -128, 0, -64, 64, -1, 0]:
        directed.append((v, "swing"))

    rng = random.Random(RANDOM_SEED)
    rand_vals = [(rng.randint(-128, 127), "random") for _ in range(NUM_RANDOM)]

    combined = directed + rand_vals
    return [v for v, _ in combined], [lbl for _, lbl in combined]


def golden_model(stim: list[int]) -> list[int]:
    """Golden model: cumulative sum of x[n]^2 (32-bit unsigned)."""
    acc = 0
    out: list[int] = []
    for x in stim:
        acc += x * x
        out.append(acc & 0xFFFFFFFF)
    return out


def unsigned_bug_model(stim: list[int]) -> list[int]:
    """Common bug: treating 8-bit signed input as unsigned when squaring."""
    acc = 0
    out: list[int] = []
    for x in stim:
        u = x & 0xFF
        acc += u * u
        out.append(acc & 0xFFFFFFFF)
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

    mismatches: list[tuple[int, str, int, int, int, str]] = []
    has_unknown = False
    parsed_actual: list[int | None] = []

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        sq = stim[idx] * stim[idx]
        if raw.upper() == "X":
            has_unknown = True
            parsed_actual.append(None)
            mismatches.append((idx, labels[idx], stim[idx], sq, exp, "X"))
        else:
            val = int(raw)
            parsed_actual.append(val)
            if val != exp:
                mismatches.append((idx, labels[idx], stim[idx], sq, exp, str(val)))

    elapsed = time.perf_counter() - t0
    num_directed = len(stim) - NUM_RANDOM

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E12 signal_energy_acc — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E12 signal_energy_acc — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<14} | {'x[n]':>5} | {'x[n]^2':>6} | {'Exp E[n]':>10} | {'Act E[n]':>10}")
    print("-" * 66)
    for idx, case, x_cur, sq, exp_y, act in mismatches[:12]:
        print(f"{idx:>6} | {case:<14} | {x_cur:>5d} | {sq:>6d} | {exp_y:>10d} | {act:>10}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查 data_out 及内部累加寄存器是否完整复位与驱动。")
    else:
        actual_ints = [a for a in parsed_actual if a is not None]
        if len(actual_ints) == len(expected) and actual_ints[1:] == expected[:-1]:
            print("  - 输出整体比规格晚了 1 个时钟周期：检查是否把平方或累加多打了一拍寄存器。")
        elif actual_ints == unsigned_bug_model(stim):
            print("  - 检测到无符号乘法错误：负数输入被当成了无符号数相乘（如 -1 被算成了 255*255=65025），请确保乘法按有符号执行。")

    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
