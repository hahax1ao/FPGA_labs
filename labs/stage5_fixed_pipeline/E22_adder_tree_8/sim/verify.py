#!/usr/bin/env python3
"""E22: adder_tree_8 automated verification script (3-stage pipelined balanced adder tree)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "adder_tree_8.v"
TB_FILE = LAB_DIR / "sim" / "tb_adder_tree_8.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

PIPE_STAGES = 3  # S1 -> S2 -> sum_out (expected[n] = sum(stim[n - 2]) for n >= 2)
RANDOM_SEED = 202622
NUM_RANDOM = 1024

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[tuple[int, ...]], list[str], int]:
    """Return (stim_vectors, labels, num_directed)."""
    directed: list[tuple[str, tuple[int, ...]]] = [
        # Spec table vectors A, B, C, D
        ("spec_A",       (1, 2, 3, 4, 5, 6, 7, 8)),
        ("spec_B",       (10, -10, 20, -20, 30, -30, 40, -35)),
        ("spec_C_min",   (-32768, -32768, -32768, -32768, -32768, -32768, -32768, -32768)),
        ("spec_D_grp",   (-32768, -32768, -32768, -32768, 32767, 32767, 32767, 32767)),
        # Corner extremes
        ("all_zero",     (0, 0, 0, 0, 0, 0, 0, 0)),
        ("all_max",      (32767, 32767, 32767, 32767, 32767, 32767, 32767, 32767)),
        ("interleaved",  (-32768, 32767, -32768, 32767, -32768, 32767, -32768, 32767)),
        ("grp_pos_neg",  (32767, 32767, 32767, 32767, -32768, -32768, -32768, -32768)),
        # 8 single-channel impulses (catches any miswired or duplicated input port!)
        ("imp_in0",      (1001, 0, 0, 0, 0, 0, 0, 0)),
        ("imp_in1",      (0, -2002, 0, 0, 0, 0, 0, 0)),
        ("imp_in2",      (0, 0, 3003, 0, 0, 0, 0, 0)),
        ("imp_in3",      (0, 0, 0, -4004, 0, 0, 0, 0)),
        ("imp_in4",      (0, 0, 0, 0, 5005, 0, 0, 0)),
        ("imp_in5",      (0, 0, 0, 0, 0, -6006, 0, 0)),
        ("imp_in6",      (0, 0, 0, 0, 0, 0, 7007, 0)),
        ("imp_in7",      (0, 0, 0, 0, 0, 0, 0, -8008)),
    ]

    stim = [vec for _, vec in directed]
    labels = [name for name, _ in directed]
    num_directed = len(stim)

    rng = random.Random(RANDOM_SEED)
    for i in range(NUM_RANDOM):
        mode = i % 4
        if mode == 0:
            # High-magnitude negative stress
            vec = tuple(rng.randint(-32768, -24000) for _ in range(8))
        elif mode == 1:
            # High-magnitude positive stress
            vec = tuple(rng.randint(24000, 32767) for _ in range(8))
        elif mode == 2:
            # Mixed extreme corners
            vec = tuple(rng.choice([-32768, -32767, -1, 0, 1, 32766, 32767]) for _ in range(8))
        else:
            # Uniform full 16-bit signed range
            vec = tuple(rng.randint(-32768, 32767) for _ in range(8))
        stim.append(vec)
        labels.append(f"rnd_{i:04d}")

    # 2 trailing zero cycles to flush the last 2 vectors through the 3-stage pipeline
    for k in range(PIPE_STAGES - 1):
        stim.append((0, 0, 0, 0, 0, 0, 0, 0))
        labels.append(f"flush_{k}")

    return stim, labels, num_directed


def golden_model(stim: list[tuple[int, ...]]) -> list[int]:
    """Cycle-accurate 3-stage pipelined adder tree golden model."""
    s1 = [0, 0, 0, 0]
    s2 = [0, 0]
    sum_out = 0
    out: list[int] = []

    for vec in stim:
        next_s1 = [
            vec[0] + vec[1],
            vec[2] + vec[3],
            vec[4] + vec[5],
            vec[6] + vec[7],
        ]
        next_s2 = [
            s1[0] + s1[1],
            s1[2] + s1[3],
        ]
        next_sum = s2[0] + s2[1]

        s1 = next_s1
        s2 = next_s2
        sum_out = next_sum
        out.append(sum_out)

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
        "\n".join(" ".join(str(x) for x in vec) for vec in stim) + "\n",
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

    mismatches: list[tuple[int, str, int, str]] = []
    has_unknown = False

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        if "X" in raw.upper():
            has_unknown = True
            mismatches.append((idx, labels[idx], exp, raw))
            continue

        act = int(raw)
        if act != exp:
            mismatches.append((idx, labels[idx], exp, str(act)))

    elapsed = time.perf_counter() - t0
    num_random = len(stim) - num_directed

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E22 adder_tree_8 — "
            f"{len(stim)} cycles verified "
            f"({num_directed} directed + {num_random} random/flush cycles, 3-stage pipeline) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E22 adder_tree_8 — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Input Label':<13} | {'Expected sum_out':>18} | {'Actual sum_out':>18}")
    print("-" * 66)
    for idx, label, exp, act_str in mismatches[:12]:
        print(f"{idx:>6} | {label:<13} | {exp:>18} | {act_str:>18}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：检查 Stage 1、Stage 2 流水寄存器与 sum_out 是否全部在 !rst_n 时清零。")
    else:
        print("  - 若 Cycle 0/1 就输出了 36（早了 1~2 拍）：检查 Stage 1 和 Stage 2 是否都用 reg 打拍，而不是纯 wire 组合直连。")
        print("  - 若 spec_C_min / spec_D_grp 出错：检查逐级位宽是否严格为 W+1(17b) -> W+2(18b) -> W+3(19b) 且加法前显式符号扩展。")
        print("  - 若 imp_in0 ~ imp_in7 中某一路出错：检查 8 路输入端口配对是否有误接或漏接。")
    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
