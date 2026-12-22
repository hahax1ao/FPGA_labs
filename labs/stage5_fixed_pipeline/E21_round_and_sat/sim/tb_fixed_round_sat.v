`timescale 1ns/1ps

module tb_fixed_round_sat;
    reg                clk;
    reg                rst_n;
    reg  signed [32:0] data_in;

    // Instance 1: Q11.21 -> Q6.9 (OUT_F = 9, range [-64, +64))
    wire signed [15:0] q6_9_trunc;
    wire signed [15:0] q6_9_round;
    wire               q6_9_sat;

    // Instance 2: Q11.21 -> Q5.10 (OUT_F = 10, range [-32, +32))
    wire signed [15:0] q5_10_trunc;
    wire signed [15:0] q5_10_round;
    wire               q5_10_sat;

    fixed_round_sat #(
        .IN_W  (33),
        .IN_F  (21),
        .OUT_W (16),
        .OUT_F (9)
    ) dut_q6_9 (
        .clk       (clk),
        .rst_n     (rst_n),
        .data_in   (data_in),
        .trunc_out (q6_9_trunc),
        .round_out (q6_9_round),
        .sat_flag  (q6_9_sat)
    );

    fixed_round_sat #(
        .IN_W  (33),
        .IN_F  (21),
        .OUT_W (16),
        .OUT_F (10)
    ) dut_q5_10 (
        .clk       (clk),
        .rst_n     (rst_n),
        .data_in   (data_in),
        .trunc_out (q5_10_trunc),
        .round_out (q5_10_round),
        .sat_flag  (q5_10_sat)
    );

    // 100 MHz clock (period = 10 ns)
    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer           stim_fd;
    integer           out_fd;
    integer           scan_ret;
    reg signed [63:0] v_in;
    integer           cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_fixed_round_sat);

        stim_fd = $fopen("build/stim.txt", "r");
        if (stim_fd == 0) begin
            $display("[TB ERROR] Cannot open build/stim.txt");
            $finish;
        end

        out_fd = $fopen("build/sim_out.txt", "w");
        if (out_fd == 0) begin
            $display("[TB ERROR] Cannot open build/sim_out.txt");
            $finish;
        end

        // Apply reset across 2 rising clock edges
        rst_n     = 1'b0;
        data_in   = 33'sd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d\n", v_in);
            if (scan_ret == 1) begin
                data_in = v_in[32:0];
                @(posedge clk);
                #1;
                if ((^q6_9_trunc === 1'bx) || (^q6_9_round === 1'bx) || (q6_9_sat === 1'bx) ||
                    (^q5_10_trunc === 1'bx) || (^q5_10_round === 1'bx) || (q5_10_sat === 1'bx)) begin
                    $fdisplay(out_fd, "X X X X X X");
                end else begin
                    $fdisplay(out_fd, "%0d %0d %0d %0d %0d %0d",
                              q6_9_trunc, q6_9_round, q6_9_sat,
                              q5_10_trunc, q5_10_round, q5_10_sat);
                end
                cycle_cnt = cycle_cnt + 1;
                @(negedge clk);
            end
        end

        $fclose(stim_fd);
        $fclose(out_fd);
        $finish;
    end
endmodule
