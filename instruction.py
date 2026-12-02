"""Instrução montada (decodificada) pronta para execução."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from .opcodes import Opcode
from .operands import Operand


@dataclass
class Instruction:
    opcode: Opcode
    operands: List[Operand] = field(default_factory=list)
    source_line: int = -1      # linha 1-based no código-fonte
    address: int = -1          # índice no programa (PC)
    source_text: str = ""      # texto original (para disassembly/depuração)

    def disassemble(self) -> str:
        ops = ", ".join(o.to_display() for o in self.operands)
        return f"{self.opcode.mnemonic} {ops}".rstrip()
