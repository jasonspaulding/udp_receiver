module mii_rx (
    input RX_CLK,
    input [3:0] RXD,
    input RX_DV,
    input RX_ER,
    output data_out,
    output data_valid,
    output sof,
    output eof,
    output frame_good,
    output frame_bad
);

crc32 u_crc32 (
    .clk(RX_CLK),
    .init(sof),
    .data_valid(RX_DV),
    .data_in(RXD),
    .crc_out(),
    .crc_ok(crc_ok)
);

logic crc_ok; 

assign frame_good = (crc_ok && eof);
assign frame_bad = (!crc_ok && eof);




endmodule
