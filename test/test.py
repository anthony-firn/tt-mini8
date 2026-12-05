# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-FileCopyrightText: © 2026 Anthony Firn
# SPDX-License-Identifier: Apache-2.0
"""cocotb tests for tt_um_anthony_firn_mini8, the loadable-program variant.

They drive and read only the tile's pins, so the same tests run on the RTL
(`make`) and on the gate-level netlist from the hardening flow
(`make GATES=yes`, the gl_test job). Each test loads a program through the
pins, reads it back, runs it and compares every pin, every cycle, with the
instruction-set model in mini8_model.py.

Inputs change and outputs are read on the falling edge, half a cycle away
from the rising edge the CPU uses.
"""

import os
import random
import sys

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mini8_model import (  # noqa: E402
    ADD, AND, JMP, JZ, LD, LDI, OR, OUT, ST, SUB, XOR, Mini8, ins, random_program,
    rom_program,
)

LOAD = 0x80        # uio_in[7]: load mode
READ_ONLY = 0x40   # uio_in[6]: in load mode, step through without writing
UIO_OE = 0b0011_1111
RANDOM_PROGRAMS = int(os.environ.get("RANDOM_PROGRAMS", "300"))
RANDOM_SEED = int(os.environ.get("RANDOM_SEED", "20261205"))
RANDOM_RUN_CYCLES = 64

# Counts 10 down to 0 with SUB and JZ, then stops (JMP to itself at 8).
COUNTDOWN = [ins(LDI, 1), ins(ST, 1), ins(LDI, 10), ins(OUT), ins(SUB, 1),
             ins(JZ, 7), ins(JMP, 3), ins(OUT), ins(JMP, 8)] + [0] * 7
# r2 = 0xF0, r3 = 0x3C; outputs r2 & r3, r2 | r3, r2 ^ r3, then (r2 ^ r3) + r3.
BITOPS = [ins(LDI, 0xF0), ins(ST, 2), ins(LDI, 0x3C), ins(ST, 3),
          ins(LD, 2), ins(AND, 3), ins(OUT), ins(LD, 2), ins(OR, 3), ins(OUT),
          ins(LD, 2), ins(XOR, 3), ins(OUT), ins(ADD, 3), ins(OUT), ins(JMP, 15)]


def status(dut):
    """(pc, strobe, byte phase) from uio_out; checks the fixed bits."""
    uio = dut.uio_out.value.to_unsigned()
    assert dut.uio_oe.value.to_unsigned() == UIO_OE, "uio_oe"
    assert uio >> 6 == 0, "uio_out[7:6] must stay 0"
    return uio & 0xF, (uio >> 4) & 1, (uio >> 5) & 1


def run_pins(dut):
    """(uo_out, pc, strobe) in run mode, where the byte phase stays 0."""
    pc, strobe, half = status(dut)
    assert half == 0, "byte phase in run mode"
    return dut.uo_out.value.to_unsigned(), pc, strobe


async def set_mode(dut, uio_in):
    """Change uio_in (load / read-only) and let uo_out settle."""
    dut.uio_in.value = uio_in
    await Timer(100, unit="ns")


async def start(dut):
    """Start the clock and hold reset; returns on a falling edge, still in reset."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="us").start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    await FallingEdge(dut.clk)


async def reset(dut, cycles=2):
    """Hold rst_n low for `cycles` rising edges; returns on a falling edge."""
    dut.rst_n.value = 0
    for _ in range(cycles):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1


async def load(dut, words, read_only=False, junk=0, before=None):
    """From reset, send `words` op byte first (junk in the op byte's ignored
    top nibble). Before each clock uo_out shows the byte stored there: with
    read_only the clock only steps and the bytes must be `words`; when
    writing they must be `before`, the program being overwritten, if known."""
    await set_mode(dut, LOAD | (READ_ONLY if read_only else 0))
    shown = words if read_only else before
    for i, w in enumerate(words):
        for half, byte in enumerate((w >> 8, w & 0xFF)):
            assert status(dut) == (i % 16, 0, half), f"load word {i} byte {half}"
            if shown is not None:
                want = shown[i] & 0xFF if half else shown[i] >> 8
                got = dut.uo_out.value.to_unsigned()
                assert got == want, f"readback word {i} byte {half}: {got:#x}, want {want:#x}"
            if not read_only:
                dut.ui_in.value = byte | (junk << 4 if half == 0 else 0)
            await FallingEdge(dut.clk)
    dut.ui_in.value = 0


async def load_and_verify(dut, words):
    """Reset, load 16 words, reset, read them back. Leaves pc at 0 in load mode."""
    await reset(dut)
    await load(dut, words)
    await reset(dut)
    await load(dut, words, read_only=True)


async def run_and_check(dut, model, cycles):
    """Compare every pin with the model at each falling edge; returns OUT values."""
    seen = []
    for k in range(cycles):
        got, want = run_pins(dut), model.pins()
        assert got == want, f"run cycle {k}: got {got}, want {want}"
        if got[2]:
            seen.append(got[0])
        model.step()
        await FallingEdge(dut.clk)
    return seen


@cocotb.test()
async def test_reset(dut):
    """While rst_n is low the CPU sits at pc 0 with the port cleared."""
    await start(dut)
    for _ in range(4):
        assert run_pins(dut) == (0, 0, 0)
        await FallingEdge(dut.clk)


def rom_chip_pins(k):
    """(uo_out, pc, strobe) of the fixed-ROM chip (main branch) after k rising
    edges: r0, r1 set up at addresses 0-3, then a loop over 4-12 with OUT at 6."""
    pc = k if k < 4 else 4 + (k - 4) % 9
    outs_done = 0 if k <= 6 else 1 + (k - 7) // 9
    r0, r1, port = 0, 1, 0
    for _ in range(outs_done):
        port = (r0 + r1) & 0xFF
        r0, r1 = r1, port
    return port, pc, int(pc == 7)


@cocotb.test()
async def test_fibonacci(dut):
    """The fixed-ROM chip's program, loaded: the same pins, cycle by cycle."""
    prog = rom_program()
    await start(dut)
    await load_and_verify(dut, prog)
    await set_mode(dut, 0)  # 16 words loaded: pc has wrapped to 0
    model = Mini8(prog)
    seen = []
    for k in range(7 + 9 * 43):
        got = run_pins(dut)
        assert got == rom_chip_pins(k) == model.pins(), f"cycle {k}: got {got}, want {rom_chip_pins(k)}"
        if got[2]:
            seen.append(got[0])
        model.step()
        await FallingEdge(dut.clk)
    assert seen[:14] == [1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 121, 98]
    dut._log.info(f"{len(seen)} outputs, first {seen[:16]}")


@cocotb.test()
async def test_countdown(dut):
    """SUB and JZ: 10, 9, ..., 1, 0, then the program stops."""
    await start(dut)
    await load_and_verify(dut, COUNTDOWN)
    await set_mode(dut, 0)
    seen = await run_and_check(dut, Mini8(COUNTDOWN), 120)
    assert seen == list(range(10, -1, -1)), seen
    assert run_pins(dut)[1] == 8, "stopped at the JMP to itself"


@cocotb.test()
async def test_bit_ops(dut):
    """AND, OR, XOR and ADD on r2 and r3; started by a reset after loading."""
    await start(dut)
    await load_and_verify(dut, BITOPS)
    await set_mode(dut, 0)
    await reset(dut)
    seen = await run_and_check(dut, Mini8(BITOPS), 40)
    assert seen == [0x30, 0xFC, 0xCC, 0x08], [hex(v) for v in seen]


@cocotb.test()
async def test_random_programs(dut):
    """Seeded random programs: load (checking that uo_out shows the previous
    program while it is overwritten), read back, run, compare every cycle."""
    rng = random.Random(RANDOM_SEED)
    dut._log.info(f"{RANDOM_PROGRAMS} programs, seed {RANDOM_SEED}")
    await start(dut)
    ops = [0] * 16
    prev = None  # what the memory holds before the first program is not known here
    for n in range(RANDOM_PROGRAMS):
        prog = random_program(rng)
        await reset(dut)
        await load(dut, prog, junk=rng.randrange(16), before=prev)
        prev = prog
        await reset(dut)
        await load(dut, prog, read_only=True)
        await set_mode(dut, 0)
        if n % 2:  # half start from a reset, half from the load wrapping to word 0
            await reset(dut)
        model = Mini8(prog)
        for k in range(RANDOM_RUN_CYCLES):
            got, want = run_pins(dut), model.pins()
            assert got == want, f"program {n} {[f'{w:03x}' for w in prog]} cycle {k}: got {got}, want {want}"
            ops[prog[model.pc] >> 8] += 1
            model.step()
            await FallingEdge(dut.clk)
    dut._log.info(f"{RANDOM_PROGRAMS} programs passed; instructions run per opcode 0-F: {ops}")
    assert all(ops), "every opcode ran at least once"


@cocotb.test()
async def test_load_mode_mid_word(dut):
    """uio[7] dropped after an op byte: the CPU runs from there, including the
    half-written word (new op, old arg). uio[7] raised again without a reset:
    loading goes on at the CPU's pc with an op byte. uio[5] and uio[4] follow
    uio[7] at once."""
    await start(dut)
    await load_and_verify(dut, COUNTDOWN)
    await reset(dut)
    await load(dut, BITOPS[:3], before=COUNTDOWN)
    assert dut.uo_out.value.to_unsigned() == COUNTDOWN[3] >> 8, "old op byte of word 3"
    dut.ui_in.value = BITOPS[3] >> 8  # the op byte of word 3 only
    await FallingEdge(dut.clk)
    assert status(dut) == (3, 0, 1), "halfway through word 3"
    torn = BITOPS[:3] + [BITOPS[3] & 0xF00 | COUNTDOWN[3] & 0xFF] + COUNTDOWN[4:]
    await set_mode(dut, 0)
    model = Mini8(torn)
    model.pc = 3
    for k in range(12):  # run until OUT has set the strobe
        got, want = run_pins(dut), model.pins()
        assert got == want, f"run cycle {k}: got {got}, want {want}"
        if got[2]:
            break
        model.step()
        await FallingEdge(dut.clk)
    else:
        assert False, "OUT did not run"
    pc = model.pc
    await set_mode(dut, LOAD)
    assert status(dut) == (pc, 0, 0), "load mode: strobe off, op byte next"
    new = ins(LDI, 0x5A)
    for half, byte in enumerate((new >> 8, new & 0xFF)):
        assert status(dut) == (pc, 0, half), f"word {pc} byte {half}"
        old = torn[pc] & 0xFF if half else torn[pc] >> 8
        assert dut.uo_out.value.to_unsigned() == old, f"old byte {half} of word {pc}"
        dut.ui_in.value = byte
        await FallingEdge(dut.clk)
    dut.ui_in.value = 0
    await set_mode(dut, 0)
    assert run_pins(dut) == (model.port, (pc + 1) % 16, 0), "back in run mode, strobe off"
    torn[pc] = new
    await reset(dut)
    await load(dut, torn, read_only=True)


@cocotb.test()
async def test_reset_mid_load(dut):
    """Reset during a load writes nothing, clears pc and the byte phase, and
    keeps the program; loading then starts again at word 0."""
    await start(dut)
    await reset(dut)
    await load(dut, BITOPS[:5])
    dut.ui_in.value = BITOPS[5] >> 8  # the op byte of word 5 only
    await FallingEdge(dut.clk)
    assert status(dut) == (5, 0, 1), "halfway through word 5"
    dut.ui_in.value = 0xFF  # junk on the bus during reset, LOAD still high
    dut.rst_n.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
        assert status(dut) == (0, 0, 0), "reset clears pc and the byte phase"
    dut.rst_n.value = 1
    dut.ui_in.value = 0
    await load(dut, BITOPS[:5], read_only=True)  # words 0-4 survived the reset
    assert dut.uo_out.value.to_unsigned() == BITOPS[5] >> 8, "op byte of word 5"
    await load_and_verify(dut, COUNTDOWN)
    await set_mode(dut, 0)
    seen = await run_and_check(dut, Mini8(COUNTDOWN), 120)
    assert seen == list(range(10, -1, -1)), seen


@cocotb.test()
async def test_reset_mid_run(dut):
    """Reset mid-program restarts it from word 0; the program stays loaded."""
    await start(dut)
    await load_and_verify(dut, COUNTDOWN)
    await set_mode(dut, 0)
    await run_and_check(dut, Mini8(COUNTDOWN), 37)
    dut.rst_n.value = 0
    await FallingEdge(dut.clk)
    assert run_pins(dut) == (0, 0, 0), "synchronous reset after one edge"
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    seen = await run_and_check(dut, Mini8(COUNTDOWN), 120)
    assert seen == list(range(10, -1, -1)), seen
