"""Foto imutável do estado da máquina para a UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class MachineSnapshot:
    registers: List[int]        # R0..R3
    pc: int
    sp: int
    flag_zero: bool
    flag_carry: bool
    flag_neg: bool
    stack: List[int]            # conteúdo da pilha (topo no final)
    ram: List[int]
    cycles: int
    max_cycles: int
    state: str
    current_source_line: int    # linha a destacar no editor; -1 = nenhuma
    current_address: int        # endereço (PC) atual; -1 = nenhum
    last_error: Optional[str]
    output_count: int
