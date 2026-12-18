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
    localparam IDLE = 1'b0;
    localparam CALC = 1'b1;
    reg state;
    reg ni;
    reg [1:0] xj;
    reg [2:0] widx;
    reg signed [17:0] acc;
    reg signed [7:0] x0_reg, x1_reg, x2_reg, x3_reg;
    reg signed [7:0]  a;
    reg signed [7:0]  b;

    assign busy = (state == 1'b1);

    wire signed [15:0] prod = a * b;
    wire signed [17:0] next_acc = acc + $signed({{2{prod[15]}}, prod});
    wire signed [17:0] relu_out = (next_acc[17]) ? 18'sd0 : next_acc;
    

    // TODO: 2. 编写组合多路选择器 (选 x、按线性地址 widx 选权重) 与唯一 1 个有符号乘法器 + 累加/ReLU 组合逻辑
    always @(*) begin
        case (xj)
            2'd0:
                a = x0_reg;
            2'd1:
                a = x1_reg;
            2'd2:
                a = x2_reg;
            2'd3:
                a = x3_reg;  
        endcase
        case (widx)
            3'd0:
                b = W00;
            3'd1:
                b = W01;
            3'd2:
                b = W02;
            3'd3:
                b = W03;  
            3'd4:
                b = W10;
            3'd5:
                b = W11;
            3'd6:
                b = W12;
            3'd7:
                b = W13; 
        endcase
    end
    // TODO: 3. 编写时序 FSM 与数据通路更新逻辑 (含完整复位、零气泡切神经元与背靠背启动支持)
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin
            done <= 1'b0;
            y0   <= 18'sd0;
            y1   <= 18'sd0;
            acc  <= 18'sd0;
            state<= IDLE;
            ni   <= 1'b0;
            xj   <= 2'b0;
            widx <= 3'b0; 
            x0_reg <= 8'sd0;
            x1_reg <= 8'sd0;
            x2_reg <= 8'sd0;
            x3_reg <= 8'sd0;
        end else begin
            done <= 1'b0;
            case(state)
                IDLE:begin
                    if(start == 1'b1)begin
                        state <= CALC;
                        x0_reg <= x0;
                        x1_reg <= x1;
                        x2_reg <= x2;
                        x3_reg <= x3;
                        acc <= B0;
                        ni   <= 1'b0;
                        xj   <= 2'b0;
                        widx <= 3'b0;
                    end    
                end
                CALC: begin
                    widx <= widx + 3'd1;
                    if(ni == 0)begin
                        if(xj == 2'd3)begin
                            xj <= 2'd0;
                            ni <= ni + 1'b1;
                            acc <= B1;
                            y0 <= relu_out;
                        end else begin
                            acc <= next_acc;
                            xj <= xj + 1'b1;
                        end
                    end else begin
                        if(xj == 2'd3)begin
                            xj <= 2'd0;
                            ni <= 1'b0;
                            acc <= 18'sd0;
                            state <= IDLE;
                            y1 <= relu_out;
                            done <= 1'b1;
                        end else begin
                            acc <= next_acc;
                            xj <= xj + 1'b1;
                        end
                    end
                end
            endcase    
        end
    end
endmodule
