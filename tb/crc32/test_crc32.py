# test_crc32.py -- cocotb testbench for crc32.sv (cocotb 2.x)
#
# Expected ports: clk, init, data_valid, data_in[3:0], crc_out[31:0], crc_ok
#
# Timing convention used throughout: inputs are changed on the FALLING edge
# and outputs are read on the FALLING edge. The design samples on the rising
# edge in between, so the testbench never races the flip-flops.

import random
import struct
import zlib

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

# ---------------------------------------------------------------------------
# Set this to match your RTL:
#   True  -> crc_out is the raw register (no final inversion)
#   False -> crc_out is already inverted (matches zlib.crc32 directly)
CRC_OUT_IS_RAW = True

CLK_PERIOD_NS = 40        # 25 MHz, the MII clock rate at 100 Mb/s
RESIDUE = 0xDEBB20E3      # raw register after a good frame + its FCS
# ---------------------------------------------------------------------------


def expected_crc_out(data: bytes) -> int:
    """What crc_out should show after `data`, based on CRC_OUT_IS_RAW."""
    crc = zlib.crc32(data)            # zlib gives the final, inverted CRC
    return crc ^ 0xFFFFFFFF if CRC_OUT_IS_RAW else crc


async def setup(dut):
    """Start the clock and put every input in a known state."""
    Clock(dut.clk, CLK_PERIOD_NS, unit="ns").start()
    dut.init.value = 0
    dut.data_valid.value = 0
    dut.data_in.value = 0
    await FallingEdge(dut.clk)


async def start_frame(dut):
    """Pulse init for one cycle, with no data that cycle."""
    dut.init.value = 1
    await FallingEdge(dut.clk)        # rising edge in between loads FFFFFFFF
    dut.init.value = 0


async def send_nibble(dut, nibble: int):
    """Drive one nibble with data_valid for one clock cycle."""
    dut.data_in.value = nibble
    dut.data_valid.value = 1
    await FallingEdge(dut.clk)        # rising edge in between updates the CRC
    dut.data_valid.value = 0


async def send_bytes(dut, data: bytes):
    """Send bytes the way MII does: low nibble first, then high nibble."""
    for byte in data:
        await send_nibble(dut, byte & 0xF)
        await send_nibble(dut, (byte >> 4) & 0xF)


def read_crc(dut) -> int:
    return int(dut.crc_out.value)


def check(actual: int, expected: int, what: str):
    assert actual == expected, (
        f"{what}: got 0x{actual:08X}, expected 0x{expected:08X}"
    )


# ---------------------------------------------------------------------------
# Tests, simplest first
# ---------------------------------------------------------------------------

@cocotb.test()
async def test_init_loads_ones(dut):
    """After init, the raw register should be FFFFFFFF."""
    await setup(dut)
    await start_frame(dut)
    expected = 0xFFFFFFFF if CRC_OUT_IS_RAW else 0x00000000
    check(read_crc(dut), expected, "after init")


@cocotb.test()
async def test_one_nibble(dut):
    """Hand-worked example: FFFFFFFF with nibble 0x5 -> D9295C17 (raw)."""
    await setup(dut)
    await start_frame(dut)
    await send_nibble(dut, 0x5)
    expected = 0xD9295C17 if CRC_OUT_IS_RAW else 0xD9295C17 ^ 0xFFFFFFFF
    check(read_crc(dut), expected, "after nibble 0x5")


@cocotb.test()
async def test_one_byte(dut):
    """Byte 0x35 should match zlib (0x84B12BAE after inversion)."""
    await setup(dut)
    await start_frame(dut)
    await send_bytes(dut, b"\x35")
    check(read_crc(dut), expected_crc_out(b"\x35"), "byte 0x35")


@cocotb.test()
async def test_data_valid_low_holds(dut):
    """Cycles with data_valid low must not change the CRC."""
    await setup(dut)
    await start_frame(dut)
    await send_bytes(dut, b"as")
    before = read_crc(dut)
    dut.data_in.value = 0xA           # junk on the bus, but not valid
    for _ in range(5):
        await FallingEdge(dut.clk)
    check(read_crc(dut), before, "hold while data_valid low")
    await send_bytes(dut, b"df")
    check(read_crc(dut), expected_crc_out(b"asdf"), "after resuming")


@cocotb.test()
async def test_string(dut):
    """A short ASCII string."""
    data = b"asdf"
    await setup(dut)
    await start_frame(dut)
    await send_bytes(dut, data)
    check(read_crc(dut), expected_crc_out(data), f"data {data!r}")


@cocotb.test()
async def test_random_frames(dut):
    """Many random frames back to back, each started with init."""
    rng = random.Random(1234)         # fixed seed, so failures repeat
    await setup(dut)
    for n in range(100):
        data = bytes(rng.randrange(256) for _ in range(rng.randint(1, 64)))
        await start_frame(dut)
        await send_bytes(dut, data)
        check(read_crc(dut), expected_crc_out(data), f"random frame {n}")


@cocotb.test()
async def test_crc_ok_good_and_bad(dut):
    """Frame + its FCS -> crc_ok high. Corrupt one bit -> crc_ok low."""
    rng = random.Random(42)
    await setup(dut)
    for n in range(20):
        payload = bytes(rng.randrange(256) for _ in range(rng.randint(1, 64)))
        fcs = struct.pack("<I", zlib.crc32(payload))   # FCS goes out LSB first
        frame = payload + fcs

        await start_frame(dut)
        await send_bytes(dut, frame)
        assert int(dut.crc_ok.value) == 1, f"good frame {n}: crc_ok was 0"

        bad = bytearray(frame)
        bad[rng.randrange(len(bad))] ^= 1 << rng.randrange(8)
        await start_frame(dut)
        await send_bytes(dut, bytes(bad))
        assert int(dut.crc_ok.value) == 0, f"corrupted frame {n}: crc_ok was 1"