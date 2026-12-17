`timescale 1ns/1ps

module tb_block_stats;
    reg         clk;
    reg         rst_n;
    reg  [7:0]  data_in;
    wire [10:0] sum_out;
    wire [7:0]  max_out;
    wire        block_done;

    block_stats dut (
        .clk        (clk),
        .rst_n      (rst_n),
        .data_in    (data_in),
        .sum_out    (sum_out),
        .max_out    (max_out),
        .block_done (block_done)
    );

    // 100 MHz clock (period = 10 ns)
    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer stim_fd;
    integer out_fd;
    integer scan_ret;
    integer in_val;
    integer cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_block_stats);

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
        data_in   = 8'd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d\n", in_val);
            if (scan_ret == 1) begin
                data_in = in_val[7:0];
                @(posedge clk);
                #1;
                if ((^sum_out === 1'bx) || (^max_out === 1'bx) || (block_done === 1'bx)) begin
                    $fdisplay(out_fd, "X X X");
                end else begin
                    $fdisplay(out_fd, "%0d %0d %0d", sum_out, max_out, block_done);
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
