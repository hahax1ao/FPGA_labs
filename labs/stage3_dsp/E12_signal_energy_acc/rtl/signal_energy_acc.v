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

    // TODO: Compute signed square of data_in and accumulate into data_out
    //       on each rising clock edge (reset to 0 when rst_n == 0).

endmodule
