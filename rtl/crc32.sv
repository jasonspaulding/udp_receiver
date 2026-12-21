module crc32(
    input clk,
    input init,
    input data_valid,
    input [3:0] data_in,
    output [31:0] crc_out,
    output crc_ok
);

logic [31:0] crcDivisor = 32'hEDB88320; // CRC Polynomial Constant

logic [31:0] remainder; // One cycle behind for data

logic [31:0] nextRemainder; // Calculated for the current cycle to be assigned to remainder

logic bit0; // 0th bit of the remainder, held temporarily during combinational calculation

always_ff @(posedge clk) begin
    if (init) remainder <= 32'hFFFFFFFF; // Starting value for CRC32
    else if (data_valid) remainder <= nextRemainder;
end

/*
Polynomial division is performed for each nibble as follows:
    1) XOR current remainder with new nibble
    2) Take LSB of that result 
        if HIGH --> XOR with crc polynomial, then shift
        if LOW --> just shift
    3) Repeat for each bit in nibble
*/

always_comb begin
    nextRemainder = remainder;

    nextRemainder ^= {{28{1'b0}}, data_in};
    
    for (int i = 0; i < 4; i++) begin // Performs polynomial division for given nibble
        bit0 = nextRemainder[0];
        nextRemainder >>= 1;
        if (bit0) nextRemainder ^= crcDivisor;
    end
end

assign crc_out = remainder;

assign crc_ok = (crc_out == 32'hDEBB20E3) ? 1 : 0;

endmodule
