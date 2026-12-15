`default_nettype none

// Practice file for verilator --lint-only -Wall
// It has 5 deliberate problems, marked BUG 1-5. Run the lint, match each
// message to a bug, then fix them one at a time until the lint is silent.

module lint_test (
    input  logic       clk,
    input  logic       rst,
    input  logic [7:0] data_in,
    input  logic       sel,
    output logic [3:0] data_out,
    output logic [7:0] count
);

    logic [7:0] spare;            // BUG 1: declared but never used
    logic [3:0] muxed;

    // BUG 2: an 8-bit value assigned to a 4-bit signal (bits get cut off)
    assign data_out = data_in;

    // BUG 3: no else branch, so muxed must remember its old value -> a latch
    always_comb begin
        if (sel)
            muxed = data_in[3:0];
    end

    // BUG 4: blocking "=" inside a clocked block (should be "<=")
    always_ff @(posedge clk) begin
        if (rst) count = 8'd0;
        else     count = count + 8'd1;
    end

    // BUG 5: "enable" was never declared (an error because of default_nettype none)
    assign enable = sel;

endmodule