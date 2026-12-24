#!/usr/bin/env python3
"""E23: pipe3_mac automated verification script (3-stage pipelined fixed-point MAC + round + sat)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "pipe3_mac.v"
TB_FILE = LAB_DIR / "sim" / "tb_pipe3_mac.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

K_OFFSET = -38426
SHIFT = 12
HALF = 1 << (SHIFT - 1)  # 2048
MAX_OUT = 32767
MIN_OUT = -32768
PIPE_STAGES = 3
RANDOM_SEED = 202623
NUM_RANDOM = 1024

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[tuple[int, int, int]], list[str], int]:
    """Return (stim_vectors, labels, num_directed)."""
    directed: list[tuple[str, tuple[int, int, int]]] = [
        # Spec table 6 core vectors
        ("db_normal",    (12544, 12330, 0)),       # -1.299 dB, y=-665, sat=0
        ("bypass_step",  (512, 4096, 32767)),      # dynamic b_in jump, y=-5147, sat=0
        ("half_lsb_pos", (1, 2048, 32767)),        # exact +0.5 LSB round-up, y=-5658, sat=0
        ("db_neg39p8",   (6000, 12330, 0)),        # -39.77 dB, Q6.9 lossless y=-20364, sat=0
        ("zero_neg_sat", (0, 0, 0)),               # -75.05 dB -> negative sat y=-32768, sat=1
        ("round_to_sat", (10240, 15371, 32766)),   # exact +32767.5 LSB -> round triggers pos sat!
        # Additional critical boundary & bypass-alignment checks
        ("neg_half_ok",  (2048, 11315, 0)),        # exact -32768.5 LSB -> rounds to -32768, sat=0
        ("neg_over_sat", (1024, 22629, 0)),        # -32768.75 LSB -> y=-32768, sat=1
        ("half_lsb_neg", (-1, 2048, 32767)),       # exact -0.5 LSB -> rounds toward +inf to -5659
        ("below_half",   (1, 2047, 32767)),        # +0.5 LSB - 1 -> stays -5659
        ("b_impulse_0",  (12544, 12330, 0)),       # b=0 baseline before impulse
        ("b_impulse_hi", (12544, 12330, 16384)),   # single-cycle b_in=+32.0 impulse (catches b alignment bugs!)
        ("b_impulse_lo", (12544, 12330, -16384)),  # single-cycle b_in=-32.0 impulse
        ("neg_neg_max",  (-32768, -32768, 32767)), # (-32768)*(-32768) = +2^30 -> pos sat
        ("pos_neg_min",  (-32768, 32767, -32768)), # extreme negative -> neg sat
        ("pos_max_all",  (32767, 32767, 32767)),   # max positive -> pos sat
    ]

    stim = [vec for _, vec in directed]
    labels = [name for name, _ in directed]
    num_directed = len(stim)

    rng = random.Random(RANDOM_SEED)
    for i in range(NUM_RANDOM):
        mode = i % 4
        if mode == 0:
            # Thesis db_convert operating region (mostly non-saturated Q6.9 range)
            x = rng.randint(4000, 24000)
            w = rng.randint(10000, 14000)
            b = rng.randint(-8192, 8192)
        elif mode == 1:
            # Near saturation boundaries (both positive and negative)
            x = rng.choice([-32768, -24576, 10240, 20480, 32767]) + rng.randint(-16, 16)
            x = max(-32768, min(32767, x))
            w = rng.randint(-32768, 32767)
            b = rng.choice([-32768, -16384, 0, 16384, 32767])
        elif mode == 2:
            # Fine fractional LSB rounding stress (small x, varied w & b)
            x = rng.randint(-64, 64)
            w = rng.randint(-4096, 4096)
            b = rng.randint(10000, 32767)
        else:
            # Full 16-bit signed uniform random
            x = rng.randint(-32768, 32767)
            w = rng.randint(-32768, 32767)
            b = rng.randint(-32768, 32767)
        stim.append((x, w, b))
        labels.append(f"rnd_{i:04d}")

    # 2 trailing zero cycles to flush the last 2 vectors through the 3-stage pipeline
    for k in range(PIPE_STAGES - 1):
        stim.append((0, 0, 0))
        labels.append(f"flush_{k}")

    return stim, labels, num_directed


def golden_model(stim: list[tuple[int, int, int]]) -> list[tuple[int, int]]:
    """Cycle-accurate 3-stage pipeline golden model (Stage 1: mul || b+K_OFFSET, Stage 2: add, Stage 3: round+sat)."""
    # Pipeline registers (all reset to 0)
    s1_prod = 0
    s1_bias = 0
    s2_sum = 0
    y_out = 0
    sat_flag = 0

    out: list[tuple[int, int]] = []

    for x, w, b in stim:
        # Stage 1 combinational: 16x16 mul in parallel with bypass bias pre-add (b + K_OFFSET)
        next_s1_prod = x * w
        next_s1_bias = b + K_OFFSET

        # Stage 2 combinational: align bias (<< 12) and add to product (33-bit Q11.21)
        next_s2_sum = s1_prod + (s1_bias << SHIFT)

        # Stage 3 combinational: round-half-up (+2048 >> 12) and saturate to signed 16-bit Q6.9
        rounded = (s2_sum + HALF) >> SHIFT
        if rounded > MAX_OUT:
            next_y = MAX_OUT
            next_sat = 1
        elif rounded < MIN_OUT:
            next_y = MIN_OUT
            next_sat = 1
        else:
            next_y = rounded
            next_sat = 0

        # Rising edge synchronous update
        s1_prod = next_s1_prod
        s1_bias = next_s1_bias
        s2_sum = next_s2_sum
        y_out = next_y
        sat_flag = next_sat

        out.append((y_out, sat_flag))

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

    stim, labels, num_directed = generate_stimulus()
    expected = golden_model(stim)

    STIM_FILE.write_text(
        "\n".join(f"{x} {w} {b}" for x, w, b in stim) + "\n",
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
    if len(raw_lines) != len(expected):
        print(
            f"{RED}{BOLD}[FAIL]{RESET} Output length mismatch: "
            f"expected {len(expected)} cycles, got {len(raw_lines)} cycles."
        )
        sys.exit(1)

    mismatches: list[tuple[int, str, tuple[int, int], str]] = []
    has_unknown = False
    sat_count = 0

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        if exp[1] == 1:
            sat_count += 1
        if "X" in raw.upper():
            has_unknown = True
            mismatches.append((idx, labels[idx], exp, raw))
            continue

        parts = raw.split()
        if len(parts) != 2:
            mismatches.append((idx, labels[idx], exp, raw))
            continue

        act = (int(parts[0]), int(parts[1]))
        if act != exp:
            mismatches.append((idx, labels[idx], exp, f"({act[0]}, {act[1]})"))

    elapsed = time.perf_counter() - t0
    num_random = len(stim) - num_directed

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E23 pipe3_mac — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {num_random} random/flush cycles, "
            f"3-stage pipeline, {sat_count} sat events) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E23 pipe3_mac — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Input Label':<13} | {'Expected (y, sat)':>20} | {'Actual (y, sat)':>20}")
    print("-" * 68)
    for idx, label, exp, act_str in mismatches[:12]:
        exp_str = f"({exp[0]}, {exp[1]})"
        print(f"{idx:>6} | {label:<13} | {exp_str:>20} | {act_str:>20}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：检查 Stage 1/2 流水寄存器（含旁路寄存器）以及 y_out、sat_flag 是否在 !rst_n 时全清零。")
    else:
        print("  - 若 Cycle 0/1 非 0 或整体早/晚 1 拍：检查是否严格分为 3 级流水寄存器（S1 -> S2 -> y_out/sat_flag）。")
        print("  - 若 Cycle 1 出现虚假饱和 (-32768, 1)：检查是否把 b_in + K_OFFSET 放在 Stage 1 并行预加并复位清零（避免留到 Stage 2 导致复位后首拍算出 0+K_OFFSET）。")
        print("  - 若 db_normal 正确但 bypass_step / b_impulse_hi 错位：检查 b_in 是否在 Stage 1 同步打拍对齐（切勿直接跨级连入 Stage 2）。")
        print("  - 若 half_lsb_pos 差 1：检查 Stage 3 是否加 2048（+0.5 LSB）再算术右移 12 位，且使用 >>> 而非 >>。")
        print("  - 若 round_to_sat 或 neg_neg_max 溢出翻转：检查是否先扩 34 位加 2048，并遵守“先舍入、后饱和”。")
    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
