# SPDX-FileCopyrightText: © 2026 Anthony Firn
# SPDX-License-Identifier: Apache-2.0
"""Instruction-set reference model of mini8, written from the ISA, not the RTL.

One `step()` is one rising clock edge in run mode. Every update reads the
state from before the edge, as the RTL's non-blocking assignments do.
`python3 mini8_model.py` prints the first outputs of the Fibonacci program.
"""

import re
from pathlib import Path

LDI, LD, ST, ADD, SUB, AND, OR, XOR, OUT, JMP, JZ = range(1, 12)
WRITES_ACC = {LDI, LD, ADD, SUB, AND, OR, XOR}


def ins(op, arg=0):
    """One 12-bit instruction word {op[3:0], arg[7:0]}."""
    return (op & 0xF) << 8 | (arg & 0xFF)


# Opcode weights for random programs: every opcode, including the unused
# C-F (NOPs), with extra LDI, ST and OUT and few jumps, so the registers hold
# varied values and ALU results reach the pins before a loop takes over.
# NOP LDI LD ST ADD SUB AND OR XOR OUT JMP JZ C D E F
OP_WEIGHTS = [2, 6, 2, 6, 4, 4, 4, 4, 4, 8, 1, 2, 1, 1, 1, 1]


def random_program(rng):
    """16 random words: weighted opcodes, all 8 arg bits random, and half the
    LDI immediates edge values (0, 1, 0x7F, 0x80, 0xFF, a power of two) so
    the zero flag and the carries see them."""
    words = []
    for op in rng.choices(range(16), OP_WEIGHTS, k=16):
        arg = rng.randrange(256)
        if op == LDI and rng.random() < 0.5:
            arg = rng.choice([0x00, 0x01, 0x7F, 0x80, 0xFF, 1 << rng.randrange(8)])
        words.append(ins(op, arg))
    return words


def rom_program(path=Path(__file__).parent.parent / "src" / "mini8.v"):
    """The Fibonacci program from the fixed-ROM mini8.v, padded with NOPs."""
    words = [int(w, 16) for w in re.findall(r"\? 12'h([0-9A-Fa-f]{3}) :", Path(path).read_text())]
    return words + [0] * (16 - len(words))


class Mini8:
    def __init__(self, program):
        assert len(program) == 16
        self.prog = [w & 0xFFF for w in program]
        self.reset()

    def reset(self):
        self.pc = self.acc = self.port = 0
        self.zero = False
        self.r = [0, 0, 0, 0]
        self.wrote = False

    def pins(self):
        """(uo_out, uio[3:0] pc, uio[4] strobe) in run mode."""
        return self.port, self.pc, int(self.wrote)

    def step(self):
        w = self.prog[self.pc]
        op, arg = w >> 8, w & 0xFF
        rv = self.r[arg & 3]
        alu = {
            LDI: arg,
            LD: rv,
            ADD: self.acc + rv,
            SUB: self.acc - rv,
            AND: self.acc & rv,
            OR: self.acc | rv,
            XOR: self.acc ^ rv,
        }.get(op, 0) & 0xFF
        pc = (self.pc + 1) & 0xF
        if op == ST:
            self.r[arg & 3] = self.acc
        elif op == OUT:
            self.port = self.acc
        elif op == JMP or (op == JZ and self.zero):
            pc = arg & 0xF
        if op in WRITES_ACC:
            self.acc, self.zero = alu, alu == 0
        self.pc = pc
        self.wrote = op == OUT  # strobe: high for the cycle after OUT

    def outputs(self, cycles):
        """Values written by OUT within `cycles` edges from reset."""
        out = []
        for _ in range(cycles):
            self.step()
            if self.wrote:
                out.append(self.port)
        return out


if __name__ == "__main__":
    print(Mini8(rom_program()).outputs(120))
