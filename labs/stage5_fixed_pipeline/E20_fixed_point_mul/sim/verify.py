#!/usr/bin/env python3
"""E20: fixed_q_mul automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "fixed_q_mul.v"
TB_FILE = LAB_DIR / "sim" / "tb_fixed_q_mul.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

FX = 9
FW = 12
FB = 9
SHIFT = FX + FW - FB  # 12
K_OFFSET = -38426     # -75.05078125 in Q?.9 (exceeds 16-bit signed [-32768, +32767])

RANDOM_SEED = 202620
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
    """Return (stim_cycles, labels, num_directed)."""
    directed: list[tuple[str, int, int, int]] = [
        # Spec table Cycles 0~5
        ("spec0_unit",     512,     4096,   38426),   # +1.0 * +1.0 + 0 = +1.0
        ("spec1_frac",    1280,    -5120,       0),   # +2.5 * -1.25 - 75.051
        ("spec2_p2_30", -32768,   -32768,   38426),   # prod = +2^30 (31-bit overflow boundary)
        ("spec3_y_pos", -32768,   -32768,  524287),   # y = +3,063,828,480 (> +2^31-1, 32-bit pos overflow)
        ("spec4_y_neg", -32768,    32767, -524288),   # y = -3,378,585,600 (< -2^31, shifted bias alone < -2^31)
        ("spec5_dbconv", 12544,    12330,       0),   # 24.5 * 3.0103 - 75.051 ≈ -1.300 dB
        # Additional corner cases
        ("all_zero",         0,        0,       0),   # isolates K_OFFSET << 12
        ("neg_unit",      -512,     4096,   38426),   # -1.0 * +1.0
        ("neg_neg_1",     -512,    -4096,   38426),   # -1.0 * -1.0
        ("lsb_x_lsb",        1,        1,   38426),   # smallest positive product 2^-21
        ("lsb_neg",         -1,        1,   38426),   # -2^-21
        ("max_pos_prod", 32767,    32767,       0),   # max positive x & w
        ("opp_min_pos",  32767,   -32768, -524288),   # large negative prod + max negative bias
        ("bias_k0_neg",      0,        0,  -38426),   # b_in = -38426 (catches 16-bit b_in truncation)
        ("bias_16b_lo",      0,        0,  -32768),   # 16-bit signed min boundary
        ("bias_16b_hi",      0,        0,   32767),   # 16-bit signed max boundary
    ]

    stim: list[tuple[int, int, int]] = [(x, w, b) for _, x, w, b in directed]
    labels: list[str] = [name for name, _, _, _ in directed]
    num_directed = len(stim)

    rng = random.Random(RANDOM_SEED)
    for i in range(NUM_RANDOM):
        mode = i % 4
        if mode == 0:
            # High-magnitude corner stress (forces 32-bit overflow frequently)
            x = rng.choice([-32768, -32767, 32767, rng.randint(-32768, -28000), rng.randint(28000, 32767)])
            w = rng.choice([-32768, -32767, 32767, rng.randint(-32768, -28000), rng.randint(28000, 32767)])
            b = rng.choice([-524288, 524287, rng.randint(-524288, -400000), rng.randint(400000, 524287)])
        elif mode == 1:
            # db_convert realistic range: x in [0, 38*512], w ≈ 12330, small b
            x = rng.randint(0, 20000)
            w = rng.randint(12000, 13000)
            b = rng.randint(-50000, 50000)
        else:
            # Uniform full range
            x = rng.randint(-32768, 32767)
            w = rng.randint(-32768, 32767)
            b = rng.randint(-524288, 524287)
        stim.append((x, w, b))
        labels.append(f"rnd_{i:04d}")

    return stim, labels, num_directed


def golden_model(stim: list[tuple[int, int, int]]) -> list[tuple[int, int]]:
    """Exact full-precision integer golden model returning (prod_out, y_out)."""
    out: list[tuple[int, int]] = []
    for x, w, b in stim:
        prod = x * w
        y = prod + ((b + K_OFFSET) << SHIFT)
        out.append((prod, y))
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

    mismatches: list[tuple[int, str, tuple[int, int, int], tuple[int, int], str]] = []
    has_unknown = False

    for idx, (raw, inp, exp) in enumerate(zip(raw_lines, stim, expected)):
        if "X" in raw.upper():
            has_unknown = True
            mismatches.append((idx, labels[idx], inp, exp, raw))
            continue

        parts = raw.split()
        if len(parts) != 2:
            mismatches.append((idx, labels[idx], inp, exp, raw))
            continue

        act = (int(parts[0]), int(parts[1]))
        if act != exp:
            mismatches.append((idx, labels[idx], inp, exp, f"{act[0]} {act[1]}"))

    elapsed = time.perf_counter() - t0
    num_random = len(stim) - num_directed

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E20 fixed_q_mul — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {num_random} random cycles) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E20 fixed_q_mul — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(
        f"{'Cycle':>6} | {'Label':<13} | {'Input (x, w, b)':<25} | {'Exp (prod y)':<28} | {'Act (prod y)':<28}"
    )
    print("-" * 110)
    for idx, label, inp, exp, act_str in mismatches[:12]:
        inp_s = f"({inp[0]}, {inp[1]}, {inp[2]})"
        exp_s = f"{exp[0]} {exp[1]}"
        print(f"{idx:>6} | {label:<13} | {inp_s:<25} | {exp_s:<28} | {act_str:<28}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：检查 prod_out 和 y_out 是否在 !rst_n 时复位清零。")
    else:
        print("  - 若 spec2_p2_30 出错：检查乘积是否为完整 32 位有符号（(-32768)*(-32768) = +2^30）。")
        print("  - 若 spec3_y_pos / spec4_y_neg 出错：检查偏置求和与左移是否在 33 位有符号位宽下完成（32 位内左移会在 Cycle 4 溢出翻转！）。")
        print("  - 若 all_zero 出错：检查 K_OFFSET 是否保持 32 位有符号精度，且左移 SHIFT = FX + FW - FB = 12 位。")
        print("  - 若负数乘加符号异常：检查拼接符 `{...}` 是否忘记包裹 `$signed(...)`，避免隐式无符号降级。")
    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
