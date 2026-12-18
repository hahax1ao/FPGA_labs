# E16 实验笔记：固定长度数据块统计（`block_stats`）

## 1. 硬件资源与控制结构分析
- **控制寄存器**：3 位块内计数器 `cnt[2:0]`（计数 `0 ~ 7` 共 8 拍）。
- **数据通路内部寄存器**：11 位块累加器 `acc_sum[10:0]`（最大 `255 × 8 = 2040 < 2048`）、8 位块最大值寄存器 `acc_max[7:0]`。
- **输出锁存寄存器**：`sum_out[10:0]`、`max_out[7:0]`、`block_done`（1 bit）。
- **背靠背防污染策略**：采用**方案 A（块末清零）**——在 `cnt == 7` 时同拍算入当前 `data_in` 并锁存输出、拉高 `block_done` 1 拍，同时将 `acc_sum`、`acc_max`、`cnt` 清零，实现零气泡无缝切块。

## 2. 极简硬件框图（控制通路 + 数据通路）
```text
             +-----------------+
             | 3-bit cnt (0~7) |----(cnt == 7)----+--> block_done (1-cycle pulse)
             +-----------------+                  |--> CE for sum_out / max_out
                                                  +--> sync clear acc_sum / acc_max

data_in[7:0] --+--> [ + ] <-- acc_sum[10:0] ---> next_sum --+--> acc_sum (cnt<7)
               |                                            +--> sum_out (cnt==7)
               +--> [max] <-- acc_max[7:0]  ---> next_max --+--> acc_max (cnt<7)
                                                            +--> max_out (cnt==7)
```

## 3. 跨块关键拍推演（Cycle `6, 7, 8`）
- 记住波形图黄金口诀：**沿前看输入（采样），沿后看输出（更新）**。
- **Cycle 6 沿后**：`cnt=7`, `acc_sum=290`, `acc_max=80`, `sum_out=0`, `max_out=0`, `block_done=0`。
- **Cycle 7 沿后（块末）**：`cnt=0`, `acc_sum=0`, `acc_max=0`, `sum_out=300`（含当前拍 `10`）, `max_out=80`, `block_done=1`。
- **Cycle 8 沿后（新块首拍）**：`cnt=1`, `acc_sum=5`, `acc_max=5`, `sum_out=300`（保持）, `max_out=80`（保持）, `block_done=0`。

## 4. 踩坑与调试复盘
- 通过交互式 SVG 时序图填空先走通 Cycle 7/8 的沿前采样与沿后更新关系，RTL 编码一次通过 1072 拍验证且 `iverilog -Wall` 零告警。
- 工程可优化点：将 `acc_sum + {3'b0, data_in}` 与 `(data_in > acc_max) ? data_in : acc_max` 提取为公共组合 `wire`，更清晰表达共用单个加法器/比较器的硬件意图。

## 5. 可复用设计模式总结
- **固定长度背靠背分块统计模板**：`cnt` 驱动块末脉冲 + 输出使能锁存 + 内部状态同拍清零。
- **有符号场景迁移要点**：若输入改为有符号数（如 `-128 ~ +127`），全负数据块若沿用“块末 `acc_max <= 0`”，会导致 `0` 污染成虚假最大值；必须改为①块末初始化为最小负数 `-128`（`8'sb1000_0000`），或②采用**方案 B**在 `cnt == 0` 时直接用首拍 `data_in` 覆盖 `acc_max`。
