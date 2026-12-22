#!/usr/bin/env python3
"""E21: fixed_round_sat automated verification script (dual Q6.9 / Q5.10 instances + error analysis)."""

from __future__ import annotations

import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "fixed_round_sat.v"
TB_FILE = LAB_DIR / "sim" / "tb_fixed_round_sat.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

IN_W = 33
IN_F = 21
OUT_W = 16
MAX_OUT = (1 << (OUT_W - 1)) - 1   # +32767
MIN_OUT = -(1 << (OUT_W - 1))      # -32768
IN_MAX = (1 << (IN_W - 1)) - 1     # +4,294,967,295
IN_MIN = -(1 << (IN_W - 1))        # -4,294,967,296

RANDOM_SEED = 202621
NUM_RANDOM = 1024

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def sat_signed(val: int) -> tuple[int, int]:
    if val > MAX_OUT:
        return MAX_OUT, 1
    if val < MIN_OUT:
        return MIN_OUT, 1
    return val, 0


def ref_one(x: int, out_f: int) -> tuple[int, int, int]:
    shift = IN_F - out_f
    half = 1 << (shift - 1)
    t_raw = x >> shift
    r_raw = (x + half) >> shift
    t_sat, _ = sat_signed(t_raw)
    r_sat, sat_flag = sat_signed(r_raw)
    return t_sat, r_sat, sat_flag


def generate_stimulus() -> tuple[list[int], list[str], int]:
    """Return (stim_values, labels, num_directed)."""
    directed: list[tuple[str, int]] = [
        # Spec table Cycles 0~9
        ("pos_half_m1",     2047),                         # +0.5 LSB - 1 (Q6.9)
        ("pos_half_eq",     2048),                         # +0.5 LSB (Q6.9)
        ("neg_half_eq",    -2048),                         # -0.5 LSB (Q6.9)
        ("neg_half_m1",    -2049),                         # -0.5 LSB - 1 (Q6.9)
        ("db_m39p8",       round(-39.8 * (1 << IN_F))),    # -39.8 dB: Q6.9 OK, Q5.10 saturates at -32 dB!
        ("q69_rnd_sat",    32767 * 4096 + 2048),           # +32767.5 LSB (Q6.9): trunc OK, round triggers pos sat!
        ("q69_min_half",  -32768 * 4096 - 2048),           # -32768.5 LSB (Q6.9): round hits -32768 (sat=0)
        ("q69_min_sat",   -32768 * 4096 - 2049),           # -32768.5 LSB - 1 (Q6.9): triggers neg sat (sat=1)
        ("in33_max",       IN_MAX),                        # +2^32 - 1: catches 33-bit overflow on (data_in + HALF)!
        ("in33_min",       IN_MIN),                        # -2^32: extreme negative saturation
        # Additional Q6.9 & Q5.10 corner cases
        ("zero",           0),
        ("pos_1lsb_q10",   1024),                          # +0.5 LSB for Q5.10
        ("neg_1lsb_q10",  -1024),                          # -0.5 LSB for Q5.10
        ("neg_1",         -1),                             # -2^-21: trunc=-1, round=0
        ("pos_1",          1),                             # +2^-21: trunc=0, round=0
        ("q510_rnd_sat",   32767 * 2048 + 1024),           # +32767.5 LSB (Q5.10): round triggers pos sat on Q5.10!
        ("q510_min_sat",  -32768 * 2048 - 1025),           # Q5.10 neg sat boundary
        ("q69_max_ok",     32767 * 4096 + 2047),           # highest Q6.9 input without saturating
        ("db_m75p05",      -38426 * 4096),                 # K0 = -75.05 dB: saturates on BOTH Q6.9 & Q5.10
        ("db_p15p25",      round(15.25 * (1 << IN_F))),    # exact representable value on both formats
    ]

    stim = [v for _, v in directed]
    labels = [name for name, _ in directed]
    num_directed = len(stim)

    rng = random.Random(RANDOM_SEED)
    for i in range(NUM_RANDOM):
        mode = i % 4
        if mode == 0:
            # In-range for both Q6.9 and Q5.10 ([-30, +30] real) — ideal for error stats
            v = rng.randint(-30 * (1 << IN_F), 30 * (1 << IN_F))
        elif mode == 1:
            # Graduation-project dB range ([-55, -5] dB) — Q6.9 clean, Q5.10 clips below -32 dB
            v = rng.randint(-55 * (1 << IN_F), -5 * (1 << IN_F))
        elif mode == 2:
            # Near Q6.9 / Q5.10 saturation boundaries
            edge = rng.choice([
                32767 * 4096, -32768 * 4096,
                32767 * 2048, -32768 * 2048,
            ])
            v = edge + rng.randint(-8192, 8192)
        else:
            # Full 33-bit signed range (heavy saturation stress)
            v = rng.randint(IN_MIN, IN_MAX)
        stim.append(v)
        labels.append(f"rnd_{i:04d}")

    return stim, labels, num_directed


def golden_model(stim: list[int]) -> list[tuple[int, int, int, int, int, int]]:
    out: list[tuple[int, int, int, int, int, int]] = []
    for x in stim:
        t9, r9, s9 = ref_one(x, 9)
        t10, r10, s10 = ref_one(x, 10)
        out.append((t9, r9, s9, t10, r10, s10))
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


def print_error_analysis(stim: list[int], expected: list[tuple[int, int, int, int, int, int]]) -> None:
    """Print quantitative truncation vs rounding error & Q6.9 vs Q5.10 saturation comparison."""
    # Compute quantization error on all non-saturated Q6.9 random samples
    err_t_lsb: list[float] = []
    err_r_lsb: list[float] = []
    q69_sat_cnt = 0
    q510_sat_cnt = 0

    for x, (t9, r9, s9, _t10, _r10, s10) in zip(stim, expected):
        q69_sat_cnt += s9
        q510_sat_cnt += s10
        if s9 == 0 and abs(x) < 32767 * 4096:
            ideal_lsb = x / 4096.0
            err_t_lsb.append(t9 - ideal_lsb)
            err_r_lsb.append(r9 - ideal_lsb)

    mean_t = sum(err_t_lsb) / len(err_t_lsb)
    mean_r = sum(err_r_lsb) / len(err_r_lsb)
    rms_t = math.sqrt(sum(e * e for e in err_t_lsb) / len(err_t_lsb))
    rms_r = math.sqrt(sum(e * e for e in err_r_lsb) / len(err_r_lsb))
    max_t = max(abs(e) for e in err_t_lsb)
    max_r = max(abs(e) for e in err_r_lsb)

    # Extract -39.8 dB directed sample (index 4)
    _, r9_39, s9_39, _, r10_39, s10_39 = expected[4]

    print(f"\n{CYAN}[Quantization & Dynamic-Range Report]{RESET}")
    print(f"  Q6.9 Non-Saturated Samples ({len(err_t_lsb)} pts):")
    print(f"    Trunc (>>>12) : mean = {mean_t:+.4f} LSB, RMSE = {rms_t:.4f} LSB, max|err| = {max_t:.4f} LSB")
    print(f"    Round (+0.5)  : mean = {mean_r:+.4f} LSB, RMSE = {rms_r:.4f} LSB, max|err| = {max_r:.4f} LSB")
    print(f"  Graduation-Project -39.800 dB Case:")
    print(f"    Q6.9  (OUT_F=9)  -> raw = {r9_39:6d} ({r9_39/512.0:+.4f} dB), sat_flag = {s9_39}  [OK]")
    print(f"    Q5.10 (OUT_F=10) -> raw = {r10_39:6d} ({r10_39/1024.0:+.4f} dB), sat_flag = {s10_39}  [CLIPPED by {-39.8 - r10_39/1024.0:+.2f} dB!]")
    print(f"  Total Saturated Cycles: Q6.9 = {q69_sat_cnt} / {len(stim)}, Q5.10 = {q510_sat_cnt} / {len(stim)}")


def main() -> None:
    t0 = time.perf_counter()
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    stim, labels, num_directed = generate_stimulus()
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

    mismatches: list[tuple[int, str, int, tuple[int, ...], str]] = []
    has_unknown = False

    for idx, (raw, inp, exp) in enumerate(zip(raw_lines, stim, expected)):
        if "X" in raw.upper():
            has_unknown = True
            mismatches.append((idx, labels[idx], inp, exp, raw))
            continue

        parts = raw.split()
        if len(parts) != 6:
            mismatches.append((idx, labels[idx], inp, exp, raw))
            continue

        act = tuple(int(p) for p in parts)
        if act != exp:
            mismatches.append((idx, labels[idx], inp, exp, " ".join(str(v) for v in act)))

    elapsed = time.perf_counter() - t0
    num_random = len(stim) - num_directed

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E21 fixed_round_sat — "
            f"{len(stim)} cycles × 2 formats (Q6.9 & Q5.10) verified "
            f"({num_directed} directed + {num_random} random cycles) in {elapsed:.2f}s"
        )
        print_error_analysis(stim, expected)
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E21 fixed_round_sat — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles (format: q69_t q69_r q69_sat | q510_t q510_r q510_sat):{RESET}")
    print(
        f"{'Cycle':>5} | {'Label':<12} | {'data_in':>14} | {'Expected (Q6.9 | Q5.10)':<36} | {'Actual (Q6.9 | Q5.10)':<36}"
    )
    print("-" * 114)
    for idx, label, inp, exp, act_str in mismatches[:12]:
        exp_s = f"{exp[0]} {exp[1]} {exp[2]} | {exp[3]} {exp[4]} {exp[5]}"
        ap = act_str.split()
        act_fmt = f"{ap[0]} {ap[1]} {ap[2]} | {ap[3]} {ap[4]} {ap[5]}" if len(ap) == 6 else act_str
        print(f"{idx:>5} | {label:<12} | {inp:>14} | {exp_s:<36} | {act_fmt:<36}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：检查 trunc_out、round_out、sat_flag 是否在 !rst_n 时复位清零。")
    else:
        print("  - 若 in33_max (+4294967295) 翻成 -32768：检查加 HALF 前是否先把 data_in 符号扩展到 IN_W+1 (34位) 有符号！")
        print("  - 若 q69_rnd_sat / q510_rnd_sat 出错：检查是否严格遵守“先舍入、后饱和”（+32767.5 进位成 +32768 后必须钳回 +32767 且 sat_flag=1）。")
        print("  - 若负数通道出错：检查右移是否使用了算术右移 `>>>`（不能用逻辑右移 `>>`），且比较上下限 MAX_OUT/MIN_OUT 必须为 signed。")
        print("  - 若仅 Q5.10 出错而 Q6.9 正确：检查 SHIFT/HALF 是否根据参数 IN_F - OUT_F 动态推导，而非写死 12。")
    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
