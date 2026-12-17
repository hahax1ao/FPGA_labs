`timescale 1ns/1ps

// ============================================================================
// Lab E15: 8-Point Two-Channel Sliding Cross-Correlator (cross_correlator)
// Interface: V1 pure functional (clk, rst_n, data_x, data_y, corr_out)
// ============================================================================

module cross_correlator (
    input  wire               clk,
    input  wire               rst_n,
    input  wire signed [7:0]  data_x,
    input  wire signed [7:0]  data_y,
    output reg  signed [18:0] corr_out
);

    // TODO: Implement 8-point signed sliding cross-correlator:
    //       R[n] = sum_{i=0}^{7} (x[n-i] * y[n-i])
    //            = R[n-1] + m[n] - m[n-8]
    reg signed [15:0] buffer [0:7];
    wire signed [15:0] data_mult;
    assign data_mult = $signed(data_x) * $signed(data_y);
    wire signed [18:0] next_corr = corr_out + {{3{data_mult[15]}},data_mult} - {{3{buffer[7][15]}},buffer[7]};
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            corr_out <= 19'sd0;
            for(integer i = 0; i < 8; i = i + 1) begin
                buffer[i] <= 16'sd0;
            end
        end else begin
            corr_out <= next_corr;
            for(integer i = 7; i > 0; i = i - 1) begin
                buffer[i] <= buffer[i-1];
            end
            buffer[0] <= data_mult;
        end
    end
endmodule
