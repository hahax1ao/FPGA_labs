#!/usr/bin/env python3
"""E16: block_stats automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "block_stats.v"
TB_FILE = LAB_DIR / "sim" / "tb_block_stats.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

BLOCK_LEN = 8
RANDOM_SEED = 202616
NUM_RANDOM = 1024  # 128 blocks

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[int], list[str]]:
    """Return 6 directed blocks (48 cycles) + 128 random blocks (1024 cycles)."""
    directed_blocks: list[tuple[str, list[int]]] = [
        ("blk0_spec", [10, 50, 20, 80, 30, 40, 60, 10]),
        ("blk1_small", [5, 5, 5, 5, 5, 5, 5, 5]),
        ("blk2_max0", [250, 1, 2, 3, 4, 5, 6, 7]),
        ("blk3_max7", [1, 2, 3, 4, 5, 6, 7, 255]),
        ("blk4_full", [255, 255, 255, 255, 255, 255, 255, 255]),
        ("blk5_zero", [0, 0, 0, 0, 0, 0, 0, 0]),
    ]

    xs: list[int] = []
    labels: list[str] = []
    for name, vals in directed_blocks:
        for i, v in enumerate(vals):
            xs.append(v)
            labels.append(f"{name}_{i}")

    rng = random.Random(RANDOM_SEED)
    for _ in range(NUM_RANDOM):
        xs.append(rng.randint(0, 255))
        labels.append("random")

    return xs, labels


def golden_model(xs: list[int]) -> list[tuple[int, int, int]]:
    """Golden 8-sample block statistics returning list of (sum_out, max_out, block_done)."""
    acc = 0
    cur_max = 0
    sum_out = 0
    max_out = 0
    out: list[tuple[int, int, int]] = []

    for idx, x in enumerate(xs):
        pos = idx % BLOCK_LEN
        if pos == 0:
            acc = x
            cur_max = x
            done = 0
        elif pos == BLOCK_LEN - 1:
            sum_out = acc + x
            max_out = x if x > cur_max else cur_max
            done = 1
            acc = 0
            cur_max = 0
        else:
            acc += x
            if x > cur_max:
                cur_max = x
            done = 0
        out.append((sum_out, max_out, done))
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

    xs, labels = generate_stimulus()
    expected = golden_model(xs)

    STIM_FILE.write_text("\n".join(str(v) for v in xs) + "\n", encoding="utf-8")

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

    mismatches: list[tuple[int, str, int, tuple[int, int, int], str]] = []
    has_unknown = False
    parsed: list[tuple[int, int, int] | None] = []

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        parts = raw.split()
        if len(parts) != 3 or any("X" in p.upper() for p in parts):
            has_unknown = True
            parsed.append(None)
            mismatches.append((idx, labels[idx], xs[idx], exp, "X X X"))
        else:
            act = (int(parts[0]), int(parts[1]), int(parts[2]))
            parsed.append(act)
            if act != exp:
                mismatches.append((idx, labels[idx], xs[idx], exp, f"{act[0]} {act[1]} {act[2]}"))

    elapsed = time.perf_counter() - t0
    num_directed = len(xs) - NUM_RANDOM

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E16 block_stats — "
            f"{len(xs)} cycles verified "
            f"({num_directed} directed + {NUM_RANDOM} random) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E16 block_stats — "
        f"{len(mismatches)} / {len(xs)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<13} | {'x[n]':>4} | {'Exp (sum,max,done)':<20} | {'Act (sum,max,done)':<20}")
    print("-" * 74)
    for idx, case, x_cur, exp, act_str in mismatches[:12]:
        exp_str = f"{exp[0]} {exp[1]} {exp[2]}"
        print(f"{idx:>6} | {case:<13} | {x_cur:>4d} | {exp_str:<20} | {act_str:<20}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查计数器 cnt、内部累加/最大值寄存器及 3 个输出是否全部复位。")
    else:
        valid = [p for p in parsed if p is not None]
        if len(valid) == len(expected) and valid[1:] == expected[:-1]:
            print("  - 全部输出比规格晚了 1 个时钟周期：检查 block_done 与输出更新是否在 cnt == 7 当拍完成。")
        elif len(valid) >= 16 and valid[7][2] == 1 and valid[15][2] == 1:
            if valid[7][0] != expected[7][0] or valid[31][1] != expected[31][1]:
                print("  - 块末（cnt == 7）锁存时可能漏掉了当前拍的 data_in（只输出了前 7 个点的累加/最大值）。")
            elif valid[15][1] == 80:
                print("  - 跨块时内部 cur_max 未清零，Block 1 被 Block 0 的最大值 80 污染了！")

    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
