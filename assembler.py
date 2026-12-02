"""Assembler (montador) da linguagem assembly simplificada -> ISA da VM.

Sintaxe:
  - Comentários com ';' (até o fim da linha).
  - Rótulos 'nome:' no início de uma linha; podem dividir linha com instrução.
  - Uma instrução por linha: MNEMONICO op1, op2
  - Registradores: R0, R1, R2, R3
  - Imediatos: 123, -5, +7, 0x1A, 0X1a, 0b1010, 0B11
  - Memória explícita: [N] endereço direto, [Rn] registrador-indireto
  - Saltos: JMP/CALL/JZ/JE/JNZ/JNE/JG/JL rótulo  (ou endereço numérico)
  - Mnemônicos insensíveis a maiúsculas/minúsculas; aliases JE=JZ, JNE=JNZ,
    OUT=PRINT, IN=READ.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from .opcodes import Opcode
from .operands import Operand, OperandKind
from .instruction import Instruction
from .errors import AssemblyError, AssemblyResult

# Nomes de mnemônicos (incluindo aliases) -> Opcode
MNEMONICS: Dict[str, Opcode] = {
    "NOP": Opcode.NOP,
    "MOV": Opcode.MOV,
    "LOAD": Opcode.LOAD,
    "STORE": Opcode.STORE,
    "PUSH": Opcode.PUSH,
    "POP": Opcode.POP,
    "ADD": Opcode.ADD,
    "SUB": Opcode.SUB,
    "MUL": Opcode.MUL,
    "DIV": Opcode.DIV,
    "INC": Opcode.INC,
    "DEC": Opcode.DEC,
    "AND": Opcode.AND,
    "OR": Opcode.OR,
    "XOR": Opcode.XOR,
    "NOT": Opcode.NOT,
    "CMP": Opcode.CMP,
    "JMP": Opcode.JMP,
    "JZ": Opcode.JZ,
    "JE": Opcode.JZ,     # alias
    "JNZ": Opcode.JNZ,
    "JNE": Opcode.JNZ,   # alias
    "JG": Opcode.JG,
    "JL": Opcode.JL,
    "CALL": Opcode.CALL,
    "RET": Opcode.RET,
    "HALT": Opcode.HALT,
    "PRINT": Opcode.PRINT,
    "OUT": Opcode.PRINT,  # alias
    "READ": Opcode.READ,
    "IN": Opcode.READ,    # alias
}

# Quantidade de operandos esperada por opcode
OPERAND_COUNT: Dict[Opcode, int] = {
    Opcode.NOP: 0,
    Opcode.MOV: 2,
    Opcode.LOAD: 2,
    Opcode.STORE: 2,
    Opcode.PUSH: 1,
    Opcode.POP: 1,
    Opcode.ADD: 2,
    Opcode.SUB: 2,
    Opcode.MUL: 2,
    Opcode.DIV: 2,
    Opcode.INC: 1,
    Opcode.DEC: 1,
    Opcode.AND: 2,
    Opcode.OR: 2,
    Opcode.XOR: 2,
    Opcode.NOT: 1,
    Opcode.CMP: 2,
    Opcode.JMP: 1,
    Opcode.JZ: 1,
    Opcode.JNZ: 1,
    Opcode.JG: 1,
    Opcode.JL: 1,
    Opcode.CALL: 1,
    Opcode.RET: 0,
    Opcode.HALT: 0,
    Opcode.PRINT: 1,
    Opcode.READ: 1,
}

JUMP_OPS = {Opcode.JMP, Opcode.JZ, Opcode.JNZ, Opcode.JG, Opcode.JL, Opcode.CALL}

_LABEL_RE = re.compile(r"^\s*([A-Za-z_.$][A-Za-z0-9_.$]*)\s*:\s*")
_REG_RE = re.compile(r"^[Rr]([0-3])$")
_INT_RE = re.compile(r"^[+-]?(0[xX][0-9A-Fa-f]+|0[bB][01]+|[0-9]+)$")

# 'Value source' kinds (não inclui LABEL em posições de valor)
_VALUE_KINDS = {OperandKind.REGISTER, OperandKind.IMMEDIATE, OperandKind.MEMORY}


def _strip_comment(line: str) -> str:
    idx = line.find(";")
    if idx >= 0:
        line = line[:idx]
    return line


def _try_parse_int(s: str) -> Optional[int]:
    s = s.strip()
    if not _INT_RE.match(s):
        return None
    sign = 1
    body = s
    if body[0] == "+":
        body = body[1:]
    elif body[0] == "-":
        sign = -1
        body = body[1:]
    if body[:2].lower() == "0x":
        digits, base = body[2:], 16
    elif body[:2].lower() == "0b":
        digits, base = body[2:], 2
    else:
        digits, base = body, 10
    if not digits:
        return None
    try:
        value = sign * int(digits, base)
    except ValueError:
        return None
    if value < -2**31 or value > 2**31 - 1:
        return None
    return value


def _try_parse_register(s: str) -> Optional[int]:
    m = _REG_RE.match(s.strip())
    return int(m.group(1)) if m else None


class Assembler:
    """Monta código assembly simplificado em instruções da VM."""

    def assemble(self, source: str) -> AssemblyResult:
        errors: List[AssemblyError] = []
        labels: Dict[str, int] = {}
        raw_lines: List[Tuple[int, str]] = []   # (linha 1-based, texto da instrução)

        # ---------- Passo 1: rótulos + coleta de instruções ----------
        for line_no, original in enumerate(source.splitlines(), start=1):
            line = _strip_comment(original).rstrip()
            # extrai rótulos no início (pode haver vários)
            while True:
                m = _LABEL_RE.match(line)
                if not m:
                    break
                name = m.group(1)
                key = name.lower()
                if key in labels:
                    errors.append(AssemblyError(line_no, f"rótulo duplicado '{name}'"))
                labels[key] = len(raw_lines)   # endereço = índice no programa
                line = line[m.end():]
            if line.strip() == "":
                continue
            raw_lines.append((line_no, line.strip()))

        # ---------- Passo 2: emitir instruções ----------
        instructions: List[Instruction] = []
        for line_no, text in raw_lines:
            instr = self._parse_instruction(text, line_no, labels, errors)
            if instr is not None:
                instr.address = len(instructions)
                instructions.append(instr)

        return AssemblyResult(
            success=len(errors) == 0,
            instructions=instructions,
            errors=errors,
            labels=labels,
        )

    # ------------------------------------------------------------------
    def _parse_instruction(
        self,
        text: str,
        line_no: int,
        labels: Dict[str, int],
        errors: List[AssemblyError],
    ) -> Optional[Instruction]:
        # separa mnemônico do resto
        m = re.match(r"^(\S+)\s*(.*)$", text.strip(), re.DOTALL)
        if not m:
            errors.append(AssemblyError(line_no, "linha inválida"))
            return None
        mnemonic = m.group(1)
        operands_text = m.group(2).strip()

        opcode = MNEMONICS.get(mnemonic.upper())
        if opcode is None:
            errors.append(AssemblyError(line_no, f"instrução inválida '{mnemonic}'"))
            return None

        # tokeniza operandos por vírgula
        tokens: List[str] = []
        if operands_text:
            tokens = [t.strip() for t in operands_text.split(",")]

        expected = OPERAND_COUNT[opcode]
        if len(tokens) != expected:
            errors.append(
                AssemblyError(
                    line_no,
                    f"{opcode.mnemonic} espera {expected} operando(s), "
                    f"recebido {len(tokens)}",
                )
            )
            return None

        # descarta tokens vazios
        if any(t == "" for t in tokens):
            errors.append(AssemblyError(line_no, "operando vazio"))
            return None

        allow_label = opcode in JUMP_OPS
        operands: List[Operand] = []
        ok = True
        for tok in tokens:
            op = self._parse_operand(tok, line_no, allow_label, errors)
            if op is None:
                ok = False
            else:
                operands.append(op)
        if not ok:
            return None

        # resolve rótulos
        for i, op in enumerate(operands):
            if op.kind is OperandKind.LABEL:
                key = (op.label or "").lower()
                if key not in labels:
                    errors.append(
                        AssemblyError(line_no, f"rótulo inexistente '{op.label}'")
                    )
                    ok = False
                else:
                    operands[i] = op.with_resolved_address(labels[key])
        if not ok:
            return None

        # validação de tipos por slot
        if not self._validate_kinds(opcode, operands, line_no, errors):
            return None

        return Instruction(
            opcode=opcode,
            operands=operands,
            source_line=line_no,
            source_text=text.strip(),
        )

    # ------------------------------------------------------------------
    def _parse_operand(
        self,
        tok: str,
        line_no: int,
        allow_label: bool,
        errors: List[AssemblyError],
    ) -> Optional[Operand]:
        s = tok.strip()
        if s == "":
            errors.append(AssemblyError(line_no, "operando vazio"))
            return None

        # memória explícita [N] ou [Rn]
        if s.startswith("["):
            if not s.endswith("]"):
                errors.append(AssemblyError(line_no, f"operando de memória malformado '{s}'"))
                return None
            inner = s[1:-1].strip()
            if inner == "":
                errors.append(AssemblyError(line_no, "endereço de memória vazio"))
                return None
            reg = _try_parse_register(inner)
            if reg is not None:
                return Operand.mem_reg(reg)
            addr = _try_parse_int(inner)
            if addr is not None:
                return Operand.mem_const(addr)
            errors.append(AssemblyError(line_no, f"endereço de memória inválido '{inner}'"))
            return None

        # registrador
        reg = _try_parse_register(s)
        if reg is not None:
            return Operand.reg(reg)

        # imediato numérico
        val = _try_parse_int(s)
        if val is not None:
            return Operand.imm(val)

        # rótulo (só em saltos)
        if allow_label and re.match(r"^[A-Za-z_.$][A-Za-z0-9_.$]*$", s):
            return Operand.label_ref(s)

        errors.append(AssemblyError(line_no, f"operando inválido '{s}'"))
        return None

    # ------------------------------------------------------------------
    def _validate_kinds(
        self,
        opcode: Opcode,
        ops: List[Operand],
        line_no: int,
        errors: List[AssemblyError],
    ) -> bool:
        def err(msg: str) -> bool:
            errors.append(AssemblyError(line_no, msg))
            return False

        def is_reg(o: Operand) -> bool:
            return o.kind is OperandKind.REGISTER

        def is_value(o: Operand) -> bool:
            return o.kind in _VALUE_KINDS

        def is_mem(o: Operand) -> bool:
            return o.kind is OperandKind.MEMORY

        if opcode in (Opcode.NOP, Opcode.RET, Opcode.HALT):
            return True

        if opcode in JUMP_OPS:
            if not (ops[0].kind in (OperandKind.LABEL, OperandKind.IMMEDIATE)):
                return err("destino de salto deve ser um rótulo ou endereço numérico")
            return True

        if opcode is Opcode.MOV:
            if not is_reg(ops[0]):
                return err("MOV: destino deve ser um registrador (R0..R3)")
            if not is_value(ops[1]):
                return err("MOV: origem inválida")
            return True

        if opcode is Opcode.LOAD:
            if not is_reg(ops[0]):
                return err("LOAD: destino deve ser um registrador (R0..R3)")
            if not is_mem(ops[1]):
                return err("LOAD: origem deve ser memória explícita [addr]")
            return True

        if opcode is Opcode.STORE:
            if not is_mem(ops[0]):
                return err("STORE: destino deve ser memória explícita [addr]")
            if not is_value(ops[1]):
                return err("STORE: valor deve ser registrador ou imediato")
            if ops[1].kind is OperandKind.MEMORY:
                return err("STORE: valor não pode ser memória; use um registrador temporário")
            return True

        if opcode is Opcode.PUSH:
            if not is_value(ops[0]):
                return err("PUSH: operando inválido")
            return True

        if opcode is Opcode.POP:
            if not is_reg(ops[0]):
                return err("POP: destino deve ser um registrador (R0..R3)")
            return True

        if opcode in (Opcode.ADD, Opcode.SUB, Opcode.MUL, Opcode.DIV,
                      Opcode.AND, Opcode.OR, Opcode.XOR):
            if not is_reg(ops[0]):
                return err(f"{opcode.mnemonic}: destino deve ser um registrador (R0..R3)")
            if not is_value(ops[1]):
                return err(f"{opcode.mnemonic}: origem inválida")
            return True

        if opcode is Opcode.CMP:
            if not is_value(ops[0]) or not is_value(ops[1]):
                return err("CMP: operandos inválidos")
            return True

        if opcode in (Opcode.INC, Opcode.DEC, Opcode.NOT):
            if not is_reg(ops[0]):
                return err(f"{opcode.mnemonic}: operando deve ser um registrador (R0..R3)")
            return True

        if opcode is Opcode.PRINT:
            if not is_value(ops[0]):
                return err("PRINT: operando inválido")
            return True

        if opcode is Opcode.READ:
            if not is_reg(ops[0]):
                return err("READ: destino deve ser um registrador (R0..R3)")
            return True

        return True
