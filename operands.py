"""Operandos de instrução da VM."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import Optional


class OperandKind(Enum):
    REGISTER = auto()   # R0..R3
    IMMEDIATE = auto()  # constante inteira
    MEMORY = auto()     # [N] endereço direto | [Rn] registrador-indireto
    LABEL = auto()      # rótulo de programa (resolvido para endereço no assembler)


@dataclass(frozen=True)
class Operand:
    kind: OperandKind
    register: int = 0           # REGISTER: índice; MEMORY + mem_uses_register: base
    value: int = 0              # IMMEDIATE: valor; MEMORY: end. const.; LABEL: end. resolvido
    mem_uses_register: bool = False
    label: Optional[str] = None

    # ---- construtores -------------------------------------------------
    @staticmethod
    def reg(r: int) -> "Operand":
        return Operand(OperandKind.REGISTER, register=r)

    @staticmethod
    def imm(v: int) -> "Operand":
        return Operand(OperandKind.IMMEDIATE, value=v)

    @staticmethod
    def mem_const(addr: int) -> "Operand":
        return Operand(OperandKind.MEMORY, value=addr)

    @staticmethod
    def mem_reg(r: int) -> "Operand":
        return Operand(OperandKind.MEMORY, register=r, mem_uses_register=True)

    @staticmethod
    def label_ref(name: str) -> "Operand":
        return Operand(OperandKind.LABEL, label=name)

    def with_resolved_address(self, addr: int) -> "Operand":
        # rótulo resolvido vira alvo numérico (endereço no programa)
        return replace(self, kind=OperandKind.IMMEDIATE, value=addr)

    def to_display(self) -> str:
        if self.kind is OperandKind.REGISTER:
            return f"R{self.register}"
        if self.kind is OperandKind.IMMEDIATE:
            return str(self.value)
        if self.kind is OperandKind.MEMORY:
            inner = f"R{self.register}" if self.mem_uses_register else str(self.value)
            return f"[{inner}]"
        if self.kind is OperandKind.LABEL:
            return self.label or f"#{self.value}"
        return "?"
