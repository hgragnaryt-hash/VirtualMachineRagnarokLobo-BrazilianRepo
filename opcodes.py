"""Conjunto de instruções (ISA) da Virtual Machine."""

from __future__ import annotations

from enum import Enum, auto


class Opcode(Enum):
    # Sistema
    NOP = auto()

    # Dados e memória
    MOV = auto()     # MOV dest, src            -> dest = src
    LOAD = auto()    # LOAD dest, [addr]        -> dest = RAM[addr]
    STORE = auto()   # STORE [addr], src        -> RAM[addr] = src
    PUSH = auto()    # PUSH src                 -> empilha
    POP = auto()     # POP dest                 -> dest = desempilha

    # Aritmética e lógica
    ADD = auto()     # ADD dest, src            -> dest += src
    SUB = auto()     # SUB dest, src            -> dest -= src
    MUL = auto()     # MUL dest, src            -> dest *= src
    DIV = auto()     # DIV dest, src            -> dest /= src (truncado); erro se src==0
    INC = auto()     # INC dest                 -> dest++
    DEC = auto()     # DEC dest                 -> dest--
    AND = auto()     # AND dest, src            -> dest &= src
    OR = auto()      # OR  dest, src            -> dest |= src
    XOR = auto()     # XOR dest, src            -> dest ^= src
    NOT = auto()     # NOT dest                 -> dest = ~dest
    CMP = auto()     # CMP a, b                 -> compara (a-b) sem gravar

    # Controle de fluxo
    JMP = auto()     # JMP target
    JZ = auto()      # JZ target   (alias JE)   -> salta se ZERO
    JNZ = auto()     # JNZ target  (alias JNE)  -> salta se !ZERO
    JG = auto()      # JG target                -> salta se !ZERO && !NEG
    JL = auto()      # JL target                -> salta se NEG
    CALL = auto()    # CALL target              -> empilha retorno; PC = target
    RET = auto()     # RET                      -> PC = desempilha
    HALT = auto()    # HALT                     -> para

    # Entrada/saída
    PRINT = auto()   # PRINT src  (alias OUT)   -> imprime src
    READ = auto()    # READ dest  (alias IN)    -> lê inteiro

    @property
    def mnemonic(self) -> str:
        return self.name
