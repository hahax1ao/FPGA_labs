#!/usr/bin/env python3
"""E17: threshold_detect automated verification script (iverilog + vvp + Python golden model)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import time
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent.parent
BUILD_DIR = LAB_DIR / "build"
RTL_FILE = LAB_DIR / "rtl" / "threshold_detect.v"
TB_FILE = LAB_DIR / "sim" / "tb_threshold_detect.v"
VVP_FILE = BUILD_DIR / "sim.vvp"
STIM_FILE = BUILD_DIR / "stim.txt"
OUT_FILE = BUILD_DIR / "sim_out.txt"

TRIGGER_LEN = 4
CLEAR_LEN = 2
RANDOM_SEED = 202617
NUM_RANDOM = 1024

if os.name == "nt":
    os.system("")

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def generate_stimulus() -> tuple[list[tuple[int, int]], list[str]]:
    """Return directed corner cases + 1024 bursty random cycles of (data_in, threshold)."""
    directed: list[tuple[str, int, int]] = [
        # Case 1: Spec example (3-cycle glitch filtered, then 4-cycle trigger, 1-cycle dip held, 2-cycle clear)
        ("glitch_1", 120, 100),
        ("glitch_2", 130, 100),
        ("glitch_eq", 100, 100),
        ("glitch_brk", 99, 100),
        ("trig_1", 100, 100),
        ("trig_2", 150, 100),
        ("trig_3", 160, 100),
        ("trig_4", 110, 100),
        ("dip_1", 50, 100),
        ("dip_brk", 120, 100),
        ("clr_1", 80, 100),
        ("clr_2", 99, 100),
        # Case 2: Back-to-back re-trigger immediately after clear (using exact equality == 255)
        ("retrig_1", 255, 255),
        ("retrig_2", 255, 255),
        ("retrig_3", 255, 255),
        ("retrig_4", 255, 255),
        # Case 3: Dynamic threshold drop/rise while in ALARM
        ("dyn_hold", 200, 200),
        ("dyn_dip1", 199, 200),
        ("dyn_rehi", 150, 100),
        ("dyn_clr1", 0, 1),
        ("dyn_clr2", 0, 255),
        # Case 4: threshold = 0 boundary (0 >= 0 is always exceed)
        ("th0_1", 0, 0),
        ("th0_2", 0, 0),
        ("th0_3", 0, 0),
        ("th0_4", 0, 0),
        # Clear back to NORMAL before random phase
        ("prep_clr1", 10, 50),
        ("prep_clr2", 10, 50),
    ]

    stim: list[tuple[int, int]] = [(x, th) for _, x, th in directed]
    labels: list[str] = [name for name, _, _ in directed]

    # Bursty random stream so FSM exercises dozens of NORMAL <-> ALARM transitions
    rng = random.Random(RANDOM_SEED)
    burst_high = False
    burst_rem = 0
    cur_th = 128
    for _ in range(NUM_RANDOM):
        if burst_rem <= 0:
            burst_high = rng.random() < 0.55
            burst_rem = rng.randint(1, 6)
            if rng.random() < 0.25:
                cur_th = rng.randint(20, 235)
        burst_rem -= 1
        if burst_high:
            x = rng.randint(cur_th, 255)
        else:
            x = rng.randint(0, max(0, cur_th - 1))
        stim.append((x, cur_th))
        labels.append("random")

    return stim, labels


def golden_model(stim: list[tuple[int, int]]) -> list[int]:
    """Golden 2-state debounce/hysteresis FSM returning alarm_out per cycle."""
    alarm = 0
    cnt = 0
    out: list[int] = []

    for x, th in stim:
        exceed = x >= th
        if alarm == 0:
            if exceed:
                if cnt == TRIGGER_LEN - 1:
                    alarm = 1
                    cnt = 0
                else:
                    cnt += 1
            else:
                cnt = 0
        else:
            if not exceed:
                if cnt == CLEAR_LEN - 1:
                    alarm = 0
                    cnt = 0
                else:
                    cnt += 1
            else:
                cnt = 0
        out.append(alarm)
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

    STIM_FILE.write_text(
        "\n".join(f"{x} {th}" for x, th in stim) + "\n",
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

    mismatches: list[tuple[int, str, int, int, int, str]] = []
    has_unknown = False
    parsed: list[int | None] = []

    for idx, (raw, exp) in enumerate(zip(raw_lines, expected)):
        x_cur, th_cur = stim[idx]
        if "X" in raw.upper():
            has_unknown = True
            parsed.append(None)
            mismatches.append((idx, labels[idx], x_cur, th_cur, exp, "X"))
        else:
            act = int(raw)
            parsed.append(act)
            if act != exp:
                mismatches.append((idx, labels[idx], x_cur, th_cur, exp, str(act)))

    elapsed = time.perf_counter() - t0
    num_directed = len(stim) - NUM_RANDOM
    transitions = sum(1 for a, b in zip(expected, expected[1:]) if a != b)

    if not mismatches:
        print(
            f"{GREEN}{BOLD}[PASS]{RESET} E17 threshold_detect — "
            f"{len(stim)} cycles verified ({num_directed} directed + {NUM_RANDOM} random, "
            f"{transitions} state transitions) in {elapsed:.2f}s"
        )
        sys.exit(0)

    print(
        f"{RED}{BOLD}[FAIL]{RESET} E17 threshold_detect — "
        f"{len(mismatches)} / {len(stim)} cycles mismatched ({elapsed:.2f}s)"
    )
    print(f"\n{CYAN}First mismatched cycles:{RESET}")
    print(f"{'Cycle':>6} | {'Case':<11} | {'data_in':>7} | {'thresh':>6} | {'Exp':>3} | {'Act':>3}")
    print("-" * 52)
    for idx, case, x_cur, th_cur, exp, act_str in mismatches[:12]:
        print(f"{idx:>6} | {case:<11} | {x_cur:>7d} | {th_cur:>6d} | {exp:>3d} | {act_str:>3}")

    print(f"\n{YELLOW}Diagnostic hints:{RESET}")
    if has_unknown:
        print("  - 检测到不定态 X：请检查状态寄存器、连续计数器及 alarm_out 是否全部在 !rst_n 时复位。")
    else:
        valid = [p for p in parsed if p is not None]
        if len(valid) == len(expected) and valid[1:] == expected[:-1]:
            print("  - 输出整体晚了 1 拍：检查是否在 cnt == 3 (超限第4拍) / cnt == 1 (正常第2拍) 时同拍切换状态并更新 alarm_out。")
        elif len(valid) >= 12 and valid[7] == 0 and valid[15] == 0:
            print("  - 检查比较条件是否为 data_in >= threshold（包含等于，而不是 >），以及触发计数阈值是否为 4 拍。")
        elif len(valid) >= 12 and valid[8] == 0:
            print("  - ALARM 状态下仅正常 1 拍就消警了！必须连续 2 拍 data_in < threshold 才能回到 NORMAL。")

    print("  - 可运行 `make wave` 查看波形文件 build/wave.vcd 进一步定位。")
    sys.exit(1)


if __name__ == "__main__":
    main()
