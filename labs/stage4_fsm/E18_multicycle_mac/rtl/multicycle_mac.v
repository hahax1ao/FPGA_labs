`timescale 1ns/1ps
// E18: 多周期乘加运算器 (multicycle_mac)
// 功能：单乘法器时分复用实现 2 神经元 x 4 输入有符号乘加 + 偏置 + ReLU 激活
// 接口：start 启动锁存输入，8 拍串行 MAC 后拉高 done 1 拍并输出 y0/y1

module multicycle_mac #(
    parameter signed [7:0]  W00 =  8'sd12,
    parameter signed [7:0]  W01 = -8'sd25,
    parameter signed [7:0]  W02 =  8'sd40,
    parameter signed [7:0]  W03 = -8'sd18,
    parameter signed [7:0]  W10 = -8'sd30,
    parameter signed [7:0]  W11 =  8'sd15,
    parameter signed [7:0]  W12 = -8'sd10,
    parameter signed [7:0]  W13 =  8'sd50,
    parameter signed [15:0] B0  =  16'sd120,
    parameter signed [15:0] B1  = -16'sd200
) (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               start,
    input  wire signed [7:0]  x0,
    input  wire signed [7:0]  x1,
    input  wire signed [7:0]  x2,
    input  wire signed [7:0]  x3,
    output wire               busy,
    output reg                done,
    output reg  signed [17:0] y0,
    output reg  signed [17:0] y1
);

    // TODO: 1. 定义 FSM 状态编码、输入锁存寄存器、计数器 (ni, xj, widx) 与累加器

    // TODO: 2. 编写组合多路选择器 (选 x、按线性地址 widx 选权重) 与唯一 1 个有符号乘法器 + 累加/ReLU 组合逻辑

    // TODO: 3. 编写时序 FSM 与数据通路更新逻辑 (含完整复位、零气泡切神经元与背靠背启动支持)

endmodule
