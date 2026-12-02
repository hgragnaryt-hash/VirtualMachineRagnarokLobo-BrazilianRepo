"""Núcleo da Máquina Virtual (independente da interface gráfica).

Este pacote contém a VM, o assembler e a definição da ISA.
Não depende de Tkinter nem de nenhum componente gráfico.
"""

from .opcodes import Opcode
from .operands import Operand, OperandKind
from .instruction import Instruction
from .errors import (
    VmErrorCode,
    VmError,
    VmException,
    AssemblyError,
    AssemblyResult,
)
from .assembler import Assembler
from .machine import VirtualMachine, VmState, StepResult
from .snapshot import MachineSnapshot

__all__ = [
    "Opcode",
    "Operand",
    "OperandKind",
    "Instruction",
    "VmErrorCode",
    "VmError",
    "VmException",
    "AssemblyError",
    "AssemblyResult",
    "Assembler",
    "VirtualMachine",
    "VmState",
    "StepResult",
    "MachineSnapshot",
]
