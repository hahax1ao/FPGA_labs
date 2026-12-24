# E24 实验笔记：FIR 滤波器流水线优化与 Vivado 时序实战（`fir8_pipe`）

## 1. 基准版关键路径剖析（`fir8_baseline` @ `125 MHz`）
- 违例现象：`WNS = ___ ns`，违例终点 `___ / ___`，估算 $f_{\max} \approx ___ \text{ MHz}$。
- 关键路径组成（`Startpoint → ... → Endpoint`，总延迟 `___ ns`，逻辑级数 `___`）：
  - ...

## 2. 4 级流水线架构与逐级位宽推导
- 延迟线：`dly[0:6]`（`16-bit` 有符号）
- Stage 1（乘法级）：`___` 个寄存器，位宽 `___` 位
- Stage 2（8→4 加法）：`___` 个寄存器，位宽 `___` 位
- Stage 3（4→2 加法）：`___` 个寄存器，位宽 `___` 位
- Stage 4（2→1 输出）：`data_out`，位宽 `___` 位

## 3. Vivado 125 MHz（`xc7z020clg400-2`）优化前后对比

| 指标 | `fir8_baseline`（单周期） | `fir8_pipe`（4 级流水） | 变化与原因分析 |
| :--- | :---: | :---: | :--- |
| Latency（周期） | `1` | `4` | |
| Throughput（采样/拍） | `1` | `1` | |
| WNS（ns） | | | |
| 估算 $f_{\max}$（MHz） | | | |
| Data Path Delay（ns） | | | |
| Logic Levels | | | |
| DSP48E1（MREG/PREG） | | | |
| Slice LUTs | | | |
| Slice Registers（FF） | | | |
| CARRY4 | | | |

## 4. 踩坑与深度思考（复位与 DSP48E1 吸收、延迟 vs 吞吐率、毕设 125 MHz 收敛）
- 1. 为什么插了 3 级流水寄存器后，延迟从 1 拍变 4 拍，系统实际吞吐率（MSPS）反而提高了？
- 2. 观察 `DSP48E1` 报告的 `MREG/PREG`：为什么异步复位会阻止寄存器被吸收进 DSP48E1 内部？改用同步复位会带来什么变化？
- 3. 迁移到毕设 `xc7z020clg400-2 @ 125 MHz`：遇到时序违例时，如何按“读 `WNS` → 拆解 `timing_paths.rpt` → 识别最长组合段 → 插流水级 + 旁路对齐 → 复测收敛”五步闭环排查？
