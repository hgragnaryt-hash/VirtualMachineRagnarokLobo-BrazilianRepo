"""Tipos de erro da VM e do assembler."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, List, Optional

from .instruction import Instruction


class VmErrorCode(Enum):
    INVALID_INSTRUCTION = auto()   # instrução inválida / PC fora dos limites
    UNKNOWN_LABEL = auto()         # rótulo inexistente
    INVALID_OPERAND = auto()       # operando inválido
    DIVISION_BY_ZERO = auto()      # divisão por zero
    INVALID_MEMORY_ACCESS = auto() # acesso inválido à memória (SEGFAULT)
    STACK_OVERFLOW = auto()        # stack overflow
    STACK_UNDERFLOW = auto()       # stack underflow
    PC_OUT_OF_RANGE = auto()       # contador de programa fora dos limites
    CYCLE_LIMIT_EXCEEDED = auto()  # limite de ciclos por execução excedido
    ARITHMETIC_OVERFLOW = auto()   # estouro aritmético
    INPUT_MISSING = auto()         # READ sem dado de entrada


@dataclass
class VmError:
    code: VmErrorCode
    message: str
    pc: int = -1
    source_line: int = -1
    cycle: int = -1
    instruction_text: Optional[str] = None

    def __str__(self) -> str:
        loc = ""
        if self.source_line > 0:
            loc += f" (linha {self.source_line}"
            if self.pc >= 0:
                loc += f", PC={self.pc}"
            loc += ")"
        elif self.pc >= 0:
            loc += f" (PC={self.pc})"
        return f"[{self.code.name}] {self.message}{loc}"


class VmException(Exception):
    """Erro de runtime interno da VM."""

    def __init__(self, code: VmErrorCode, message: str, source_line: int = -1):
        super().__init__(message)
        self.code = code
        self.message = message
        self.source_line = source_line


@dataclass
class AssemblyError:
    line: int          # linha 1-based; 0 = geral
    message: str

    def __str__(self) -> str:
        if self.line > 0:
            return f"linha {self.line}: {self.message}"
        return self.message


@dataclass
class AssemblyResult:
    success: bool
    instructions: List[Instruction] = field(default_factory=list)
    errors: List[AssemblyError] = field(default_factory=list)
    labels: Dict[str, int] = field(default_factory=dict)
