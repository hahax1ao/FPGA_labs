`timescale 1ns/1ps

// ============================================================================
// Lab E12: Signal Squaring and Energy Accumulator (signal_energy_acc)
// Interface: V1 pure functional (clk, rst_n, data_in, data_out)
// ============================================================================

module signal_energy_acc (
    input  wire              clk,
    input  wire              rst_n,
    input  wire signed [7:0] data_in,
    output reg        [31:0] data_out
);
    wire signed [15:0] data_in_2;
    assign data_in_2 = $signed(data_in) * $signed(data_in);
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            data_out <= 32'd0;
        end else begin
            data_out <= data_out + {16'd0,  $unsigned(data_in_2)};
        end
    end
    

endmodule
