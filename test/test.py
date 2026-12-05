# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-FileCopyrightText: © 2026 Anthony Firn
# SPDX-License-Identifier: Apache-2.0
"""cocotb tests for tt_um_anthony_firn_mini8.

They drive and read only the tile's pins, so the same tests run on the RTL
(`make`) and on the gate-level netlist from the hardening flow
(`make GATES=yes`, the gl_test job).

Inputs change and outputs are read on the falling edge, half a cycle away
from the rising edge the CPU uses.
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

# The ROM program (see src/mini8.v): set up r0 = 0, r1 = 1 at addresses 0-3,
# then loop over addresses 4-12 (JMP 4 at 12). OUT is at address 6.
LOOP_START = 4
LOOP_LEN = 9
OUT_ADDR = 6
UIO_OE = 0b0001_1111


def expected_pc(k):
    """Program counter after k rising edges out of reset."""
    return k if k < LOOP_START else LOOP_START + (k - LOOP_START) % LOOP_LEN


def fibonacci_outputs(n):
    """The first n values the program writes to the port: r0 + r1, 8-bit wrap."""
    r0, r1, out = 0, 1, []
    for _ in range(n):
        s = (r0 + r1) & 0xFF
        out.append(s)
        r0, r1 = r1, s
    return out


def expected_pins(k):
    """(uo_out, pc, strobe) after k rising edges out of reset."""
    outs_done = 0 if k <= OUT_ADDR else 1 + (k - OUT_ADDR - 1) // LOOP_LEN
    port = fibonacci_outputs(outs_done)[-1] if outs_done else 0
    pc = expected_pc(k)
    return port, pc, int(pc == OUT_ADDR + 1)


def read_pins(dut):
    """(uo_out, pc, strobe) as the pins show them now; checks the fixed bits."""
    uio = dut.uio_out.value.to_unsigned()
    assert dut.uio_oe.value.to_unsigned() == UIO_OE, "uio_oe"
    assert uio >> 5 == 0, "uio_out[7:5] must stay 0"
    return dut.uo_out.value.to_unsigned(), uio & 0xF, (uio >> 4) & 1


async def start_and_reset(dut, cycles=5):
    """Start the clock, hold rst_n low for `cycles`, release on a falling edge."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="us").start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, cycles)
    await FallingEdge(dut.clk)
    assert read_pins(dut) == (0, 0, 0), "reset state"
    dut.rst_n.value = 1


async def check_cycles(dut, n, first=0):
    """Check the pins against the program at every falling edge for n cycles."""
    for k in range(first, first + n):
        got = read_pins(dut)
        assert got == expected_pins(k), f"cycle {k}: got {got}, want {expected_pins(k)}"
        await FallingEdge(dut.clk)


@cocotb.test()
async def test_reset(dut):
    """While rst_n is low the CPU sits at pc 0 with the port cleared."""
    await start_and_reset(dut)
    dut.rst_n.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
        assert read_pins(dut) == (0, 0, 0)


@cocotb.test()
async def test_fibonacci(dut):
    """Cycle-exact run: pc trace, strobe and port for 40 Fibonacci outputs."""
    await start_and_reset(dut)
    n_out = 40
    await check_cycles(dut, OUT_ADDR + 1 + LOOP_LEN * n_out)

    # Collect what a board would see: uo_out sampled when the strobe is high.
    seen = []
    for _ in range(LOOP_LEN * 3):
        port, _, strobe = read_pins(dut)
        if strobe:
            seen.append(port)
        await FallingEdge(dut.clk)
    assert seen == fibonacci_outputs(n_out + 3)[n_out:]
    dut._log.info(f"first outputs: {fibonacci_outputs(n_out + 3)[:16]}")


@cocotb.test()
async def test_reset_mid_run(dut):
    """Pulling rst_n low mid-program clears the CPU on the next clock edge."""
    await start_and_reset(dut)
    await check_cycles(dut, 50)
    dut.rst_n.value = 0
    await FallingEdge(dut.clk)
    assert read_pins(dut) == (0, 0, 0), "synchronous reset after one edge"
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await check_cycles(dut, OUT_ADDR + 1 + 2 * LOOP_LEN)
