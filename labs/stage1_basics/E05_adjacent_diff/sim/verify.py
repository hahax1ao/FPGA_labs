#!/usr/bin/env python3
"""E05: adjacent_diff automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "adjacent_diff.v"
TB_FILE = LAB_DIR / "sim" / "tb_adjacent_diff.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

RANDOM_SEED = 202605
NUM_RANDOM = 1024

# ANSI color helpers (enable VT processing on Windows consoles)
if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[int], list[str]]:
    """Return (values, labels) containing >=16 directed boundary vectors + 1024 random vectors."""
    directed: list[tuple[int, str]] = [
        # Spec example sequence
        (10, "spec_ex"),
        (25, "spec_ex"),
        (20, "spec_ex"),
        (20, "spec_ex"),
        (0, "spec_ex"),
        (255, "spec_ex"),
        # Boundary / corner cases
        (255, "const_max"),
        (0, "max_neg_jump"),
        (0, "const_zero"),
        (255, "max_pos_jump"),
        (0, "alt_255_to_0"),
        (255, "alt_0_to_255"),
        (128, "mid_step_down"),
        (127, "minus_one"),
        (128, "plus_one"),
        (1, "drop_to_1"),
        (0, "drop_to_0"),
        (254, "near_max"),
    ]

    rng = random.Random(RANDOM_SEED)
    rand_vals = [(rng.randint(0, 255), "random") for _ in range(NUM_RANDOM)]

    combined = directed + rand_vals
    values = [v for v, _ in combined]
    labels = [lbl for _, lbl in combined]
    return values, labels


def golden_model(stim: list[int]) -> list[int]:
    """Golden reference: y[n] = x[n] - x[n-1], with x[-1] = 0."""
    prev = 0
    expected: list[int] = []
    for x in stim:
        expected.append(x - prev)
        prev = x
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

    # 1. Compile with iverilog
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

    # 2. Run simulation with vvp
    run_cmd(["vvp", str(VVP_FILE)], "Simulate (vvp)")

    # 3. Parse and compare outputs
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
            f"{GREEN}{BOLD}[PASS]{RESET} E05 adjacent_diff — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E05 adjacent_diff — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<14} | {'x[n]':>5} | {'x[n-1]':>6} | {'Expected':>8} | {'Actual':>8}")
    print("-" * 62)
    for idx, case, x_cur, exp, act in mismatches[:10]:
        x_prev = 0 if idx == 0 else stim[idx - 1]
        print(f"{idx:>6} | {case:<14} | {x_cur:>5} | {x_prev:>6} | {exp:>+8d} | {act:>8}")

    # Helpful automatic diagnostics (without revealing RTL code)
    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查 data_out 及历史寄存器是否已在复位与时钟沿正确赋值。")
    else:
        # Check if output is purely delayed by 1 cycle
        actual_ints = [a for a in parsed_actual if a is not None]
        if len(actual_ints) == len(expected) and actual_ints[1:] == expected[:-1]:
            print("  - 输出整体比规格晚了 1 个时钟周期：检查是否把 data_in 先打了一拍再参与减法。")
        elif all((a == (e & 0xFF)) or (a == ((e + 256) % 256)) for a, e in zip(actual_ints, expected) if e < 0):
            print("  - 负数结果疑似发生 8 位无符号截断/回绕：检查减法操作数是否做了 9 位零扩展或有符号转换。")
        elif all(a == 0 for a in actual_ints):
            print("  - 输出恒为 0：检查组合/时序更新顺序，确认不是用刚更新后的历史值减自己。")

    print(f"  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
