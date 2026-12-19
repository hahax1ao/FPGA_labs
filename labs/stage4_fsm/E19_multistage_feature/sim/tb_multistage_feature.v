`timescale 1ns/1ps

module tb_multistage_feature;
    reg                clk;
    reg                rst_n;
    reg  signed [7:0]  i_in;
    reg  signed [7:0]  q_in;
    wire        [21:0] pwr_out;
    wire signed [21:0] diff_out;
    wire signed [21:0] cross_out;
    wire               feat_done;

    multistage_feature dut (
        .clk       (clk),
        .rst_n     (rst_n),
        .i_in      (i_in),
        .q_in      (q_in),
        .pwr_out   (pwr_out),
        .diff_out  (diff_out),
        .cross_out (cross_out),
        .feat_done (feat_done)
    );

    // 100 MHz clock (period = 10 ns)
    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer stim_fd;
    integer out_fd;
    integer scan_ret;
    integer vi, vq;
    integer cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_multistage_feature);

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
        i_in      = 8'sd0;
        q_in      = 8'sd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d %d\n", vi, vq);
            if (scan_ret == 2) begin
                i_in = vi[7:0];
                q_in = vq[7:0];
                @(posedge clk);
                #1;
                if ((feat_done === 1'bx) || (^pwr_out === 1'bx) || (^diff_out === 1'bx) || (^cross_out === 1'bx)) begin
                    $fdisplay(out_fd, "X X X X");
                end else begin
                    $fdisplay(out_fd, "%0d %0d %0d %0d", feat_done, pwr_out, diff_out, cross_out);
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
