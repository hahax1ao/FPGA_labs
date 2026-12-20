`timescale 1ns/1ps

// E19: Multi-Stage Signal Feature Calculator (Datapath + Control FSM Separation)
// Spec: see spec.md in this lab directory.

module multistage_feature (
    input  wire               clk,
    input  wire               rst_n,
    input  wire signed [7:0]  i_in,
    input  wire signed [7:0]  q_in,
    output reg         [21:0] pwr_out,
    output reg  signed [21:0] diff_out,
    output reg  signed [21:0] cross_out,
    output reg                feat_done
);
    localparam S_IDLE   = 3'd0;
    localparam S_MUL_I  = 3'd1;
    localparam S_MUL_Q  = 3'd2;
    localparam S_MUL_IQ = 3'd3;
    localparam S_OUT    = 3'd4;

    wire signed [10:0] next_sum_i, next_sum_q;
    reg signed [10:0]  sum_i, sum_q;
    reg signed  [10:0] snap_i, snap_q;
    reg [2:0] cnt;
    
    wire win_done;

    reg [2:0] state;
    reg [2:0] next_state;

    wire signed [10:0] a,b;

    reg mul_sel_a, mul_sel_b, en_pi, en_pq, en_iq,en_out;

    reg signed [21:0] reg_pi, reg_pq, reg_iq;

    assign next_sum_i = sum_i + $signed({{3{i_in[7]}},i_in});
    assign next_sum_q = sum_q + $signed({{3{q_in[7]}},q_in});
    assign win_done = (cnt == 3'd7);
    // TODO: 1. 前端连续 8 点窗口累加与快照锁存（cnt / sum / snap / win_done）
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            sum_i   <= 11'sd0;
            sum_q   <= 11'sd0;
            snap_i  <= 11'sd0;
            snap_q  <= 11'sd0;
            cnt     <= 3'd0;
        end else begin
            if(win_done == 1'b1)begin
                sum_i   <= 11'sd0;
                sum_q   <= 11'sd0;
                cnt     <= 3'd0;
                snap_i  <= next_sum_i;
                snap_q  <= next_sum_q;
            end else begin
                cnt <= cnt + 3'd1;
                sum_i <= next_sum_i;
                sum_q <= next_sum_q;
            end
        end
    end
    // TODO: 2. 后端控制通路：多状态 FSM（状态转移 + 控制信号译码）
    always @(*) begin
        case (state)
            S_IDLE: 
                if(win_done == 1'b1) begin
                    next_state = S_MUL_I;
                end else begin
                    next_state = S_IDLE;
                end
            S_MUL_I:
                next_state = S_MUL_Q;
            S_MUL_Q:
                next_state = S_MUL_IQ;
            S_MUL_IQ:
                next_state = S_OUT;
            S_OUT:
                next_state = S_IDLE;
            default: 
                next_state = S_IDLE;
        endcase
    end

    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin
            state <= S_IDLE;
        end else begin
            state <= next_state;
        end
    end

    always @(*)begin
        mul_sel_a = 1'b0;
        mul_sel_b = 1'b0;
        en_pi     = 1'b0;      
        en_pq     = 1'b0; 
        en_iq     = 1'b0; 
        en_out    = 1'b0;
        case (state)
            S_IDLE: 
                ;
            S_MUL_I: begin
                mul_sel_a = 1'b0;
                mul_sel_b = 1'b0;
                en_pi     = 1'b1;      
                en_pq     = 1'b0; 
                en_iq     = 1'b0; 
                en_out    = 1'b0;
            end
            S_MUL_Q: begin
                mul_sel_a = 1'b1;
                mul_sel_b = 1'b1;
                en_pi     = 1'b0;      
                en_pq     = 1'b1; 
                en_iq     = 1'b0; 
                en_out    = 1'b0;
            end
            S_MUL_IQ:begin
                mul_sel_a = 1'b0;
                mul_sel_b = 1'b1;
                en_pi     = 1'b0;      
                en_pq     = 1'b0; 
                en_iq     = 1'b1; 
                en_out    = 1'b0;
            end
            S_OUT:begin
                mul_sel_a = 1'b0;
                mul_sel_b = 1'b0;
                en_pi     = 1'b0;      
                en_pq     = 1'b0; 
                en_iq     = 1'b0; 
                en_out    = 1'b1;
            end
            default: 
                ;
        endcase
    end
    // TODO: 3. 后端共享数据通路：单有符号乘法器复用 + 中间寄存器 + 输出加减提交

    assign a = (mul_sel_a == 1'b0) ? snap_i : snap_q;
    assign b = (mul_sel_b == 1'b0) ? snap_i : snap_q;
    wire signed [21:0] mul = $signed(a) * $signed(b);
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n) begin
            reg_pi <= 22'sd0;
            reg_pq <= 22'sd0;
            reg_iq <= 22'sd0;
            pwr_out     <= 22'd0;
            diff_out    <= 22'sd0;
            cross_out   <= 22'sd0;
            feat_done   <= 1'b0;
        end else begin
            if(en_pi) begin
                reg_pi <= mul;
            end else if(en_pq)begin
                reg_pq <= mul;
            end else if(en_iq) begin
                reg_iq <= mul;
            end else if(en_out)begin
                pwr_out     <= $unsigned($signed(reg_pi) + $signed(reg_pq));
                diff_out    <= reg_pi - reg_pq;
                cross_out   <= reg_iq;
                feat_done   <= 1'b1;
            end else begin
                feat_done   <= 1'b0;
                reg_pi <= 22'sd0;
                reg_pq <= 22'sd0;
                reg_iq <= 22'sd0;
            end
        end
    end

endmodule
