#!/usr/bin/env python3
"""E11: signed_abs automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "signed_abs.v"
TB_FILE = LAB_DIR / "sim" / "tb_signed_abs.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

RANDOM_SEED = 202611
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
    """Return directed corner cases + full 256-value sweep + 1024 random signed 8-bit samples."""
    directed: list[tuple[int, str]] = [
        (0, "zero"),
        (1, "pos_min"),
        (-1, "neg_one"),
        (127, "pos_max"),
        (-127, "neg_127"),
        (-128, "neg_min_128"),
        (127, "swing_pos"),
        (-128, "swing_neg"),
        (127, "swing_pos"),
        (-128, "swing_neg"),
        (0, "zero_after"),
        (-2, "neg_two"),
        (2, "pos_two"),
        (-64, "neg_64"),
        (64, "pos_64"),
        (-128, "neg_min_rep"),
    ]

    # Exhaustive sweep of all 256 signed 8-bit values (-128 .. +127)
    for v in range(-128, 128):
        directed.append((v, "sweep_all"))

    rng = random.Random(RANDOM_SEED)
    rand_vals = [(rng.randint(-128, 127), "random") for _ in range(NUM_RANDOM)]

    combined = directed + rand_vals
    return [v for v, _ in combined], [lbl for _, lbl in combined]


def golden_model(stim: list[int]) -> list[int]:
    """Golden model: unsigned absolute value of 8-bit signed input (range 0..128)."""
    return [abs(x) for x in stim]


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
            f"{GREEN}{BOLD}[PASS]{RESET} E11 signed_abs — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E11 signed_abs — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<12} | {'x[n]':>5} | {'Hex':>4} | {'Exp':>4} | {'Act':>4}")
    print("-" * 50)
    for idx, case, x_cur, exp_y, act in mismatches[:12]:
        hex_str = f"0x{x_cur & 0xFF:02X}"
        print(f"{idx:>6} | {case:<12} | {x_cur:>5d} | {hex_str:>4} | {exp_y:>4d} | {act:>4}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查 data_out 是否完整复位并在每个时钟沿赋值。")
    else:
        actual_ints = [a for a in parsed_actual if a is not None]
        if len(actual_ints) == len(expected) and actual_ints[1:] == expected[:-1]:
            print("  - 输出整体比规格晚了 1 个时钟周期：检查是否多打了一拍寄存器。")
        elif all((act == ((~x) & 0xFF if x < 0 else x)) for x, act in zip(stim, actual_ints)):
            print("  - 负数结果全部少了 1：补码取相反数是“按位取反 + 1”，不能只做按位取反 ~x。")
        elif all((act == exp) for x, exp, act in zip(stim, expected, actual_ints) if x != -128):
            print("  - 仅在最负值 x = -128 (8'h80) 处出错：检查 -128 取绝对值是否被错误饱和或截断。")
        elif all((act == (x & 0xFF if x < 0 else ((-x) & 0xFF))) for x, act in zip(stim, actual_ints)):
            print("  - 符号位判断方向反了：补码最高位 data_in[7] == 1 表示负数，== 0 表示非负数。")

    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
