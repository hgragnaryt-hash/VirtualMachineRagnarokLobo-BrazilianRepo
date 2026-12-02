"""Motor da Virtual Machine: Fetch-Decode-Execute.

Arquitetura:
  - Memória de dados linear (RAM) separada da memória de programa.
  - Registradores de uso geral R0..R3 + PC + SP + FLAGS (ZERO, CARRY, NEG).
  - Pilha unificada (call / operand stack) com proteção overflow/underflow.
  - Sandbox: nenhuma instrução acessa sistema de arquivos, rede ou processos.
  - Limite configurável de ciclos por execução + parada imediata.
"""

from __future__ import annotations

from collections import deque
from enum import Enum, auto
from typing import Callable, Deque, List, Optional

from .opcodes import Opcode
from .operands import Operand, OperandKind
from .instruction import Instruction
from .errors import VmError, VmErrorCode, VmException
from .snapshot import MachineSnapshot

INT_MIN = -2**31
INT_MAX = 2**31 - 1
UINT_MASK = 0xFFFFFFFF

NUM_GENERAL_REGISTERS = 4   # R0..R3


def _i32(x: int) -> int:
    """Converte para inteiro com sinal de 32 bits (wrap-around)."""
    x &= UINT_MASK
    return x - 0x100000000 if x & 0x80000000 else x


def _trunc_div(a: int, b: int) -> int:
    """Divisão inteira truncada em direção a zero."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


class VmState(Enum):
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    HALTED = auto()
    STOPPED = auto()
    ERROR = auto()


class StepResult(Enum):
    OK = auto()
    HALTED = auto()
    ERROR = auto()


class VirtualMachine:
    def __init__(self, ram_size: int = 256, stack_size: int = 256,
                 max_cycles: int = 1_000_000):
        self.ram_size = self._clamp_size(ram_size)
        self.stack_size = self._clamp_size(stack_size)
        self.max_cycles = max(1, int(max_cycles))

        self._ram: List[int] = [0] * self.ram_size
        self._initial_ram: List[int] = [0] * self.ram_size
        self._regs: List[int] = [0] * NUM_GENERAL_REGISTERS
        self._stack: List[int] = [0] * self.stack_size

        self.pc = 0
        self.sp = 0
        self.flag_zero = False
        self.flag_carry = False
        self.flag_neg = False

        self.program: List[Instruction] = []
        self.state = VmState.IDLE
        self.cycles = 0
        self.last_error: Optional[VmError] = None

        self.output_log: List[str] = []
        self.input_queue: Deque[int] = deque()

        # callbacks opcionais (a UI pode observar; não concedem acesso ao SO)
        self.on_output: Optional[Callable[[str], None]] = None
        self.on_error: Optional[Callable[[VmError], None]] = None
        self.input_provider: Optional[Callable[[], Optional[int]]] = None

    # ------------------------------------------------------------------
    # Configuração
    # ------------------------------------------------------------------
    @staticmethod
    def _clamp_size(n: int) -> int:
        n = int(n)
        if n < 1:
            n = 1
        if n > 1_000_000:
            n = 1_000_000
        return n

    def set_ram_size(self, ram_size: int) -> None:
        self.ram_size = self._clamp_size(ram_size)
        self._ram = [0] * self.ram_size
        self._initial_ram = [0] * self.ram_size
        self.reset()

    def set_stack_size(self, stack_size: int) -> None:
        self.stack_size = self._clamp_size(stack_size)
        self._stack = [0] * self.stack_size
        self.reset()

    def set_max_cycles(self, max_cycles: int) -> None:
        self.max_cycles = max(1, int(max_cycles))

    # ------------------------------------------------------------------
    # Carregamento / reset
    # ------------------------------------------------------------------
    def load_program(self, instructions: List[Instruction]) -> None:
        self.program = list(instructions)
        self._initial_ram = list(self._ram)   # preserva conteúdo atual como base
        self.reset()

    def reset(self) -> None:
        self.pc = 0
        self.sp = 0
        self.flag_zero = False
        self.flag_carry = False
        self.flag_neg = False
        self._regs = [0] * NUM_GENERAL_REGISTERS
        self._stack = [0] * self.stack_size
        # restaura RAM ao estado inicial
        base = self._initial_ram + [0] * max(0, self.ram_size - len(self._initial_ram))
        self._ram = base[:self.ram_size]
        self.cycles = 0
        self.last_error = None
        self.output_log = []
        self.state = VmState.IDLE

    # ------------------------------------------------------------------
    # Controle de execução
    # ------------------------------------------------------------------
    def run(self) -> None:
        if self.state in (VmState.HALTED, VmState.ERROR):
            return
        self.state = VmState.RUNNING

    def pause(self) -> None:
        if self.state is VmState.RUNNING:
            self.state = VmState.PAUSED

    def stop(self) -> None:
        """Parada imediata."""
        self.state = VmState.STOPPED

    # ------------------------------------------------------------------
    # Fetch-Decode-Execute
    # ------------------------------------------------------------------
    def step(self) -> StepResult:
        if self.state is VmState.HALTED:
            return StepResult.HALTED
        if self.state is VmState.ERROR:
            return StepResult.ERROR
        if self.state is VmState.STOPPED:
            self.state = VmState.IDLE

        self.last_error = None

        # ---- FETCH ----
        if self.pc < 0 or self.pc >= len(self.program):
            return self._fail(VmErrorCode.PC_OUT_OF_RANGE,
                              "contador de programa (PC) fora dos limites / "
                              "instrução inválida", None)

        ins = self.program[self.pc]
        self.pc += 1   # avança; saltos podem sobrescrever

        # ---- DECODE + EXECUTE ----
        try:
            self._execute(ins)
        except VmException as ex:
            return self._fail(ex.code, ex.message, ins)
        except Exception as ex:  # proteção: nenhum erro derruba a aplicação
            return self._fail(VmErrorCode.INVALID_INSTRUCTION,
                              f"erro interno ao executar: {ex}", ins)

        self.cycles += 1

        if self.state is VmState.HALTED:
            return StepResult.HALTED

        if self.cycles >= self.max_cycles:
            return self._fail(VmErrorCode.CYCLE_LIMIT_EXCEEDED,
                              f"limite de ciclos excedido ({self.max_cycles})", ins)

        return StepResult.OK

    # ------------------------------------------------------------------
    # Execução das instruções
    # ------------------------------------------------------------------
    def _execute(self, ins: Instruction) -> None:
        op = ins.opcode
        args = ins.operands

        if op is Opcode.NOP:
            return

        # ---- Dados e memória ----
        if op is Opcode.MOV:
            self._set_reg(self._reg_index(args[0]), self._eval(args[1], ins))
            return
        if op is Opcode.LOAD:
            addr = self._resolve_address(args[1], ins)
            self._set_reg(self._reg_index(args[0]), self._read_mem(addr, ins))
            return
        if op is Opcode.STORE:
            addr = self._resolve_address(args[0], ins)
            self._write_mem(addr, self._eval(args[1], ins), ins)
            return
        if op is Opcode.PUSH:
            self._push(self._eval(args[0], ins), ins)
            return
        if op is Opcode.POP:
            self._set_reg(self._reg_index(args[0]), self._pop(ins))
            return

        # ---- Aritmética e lógica ----
        if op in (Opcode.ADD, Opcode.SUB, Opcode.MUL, Opcode.DIV,
                  Opcode.AND, Opcode.OR, Opcode.XOR):
            r = self._reg_index(args[0])
            a = self._regs[r]
            b = self._eval(args[1], ins)
            result, carry = self._alu(op, a, b, ins)
            self._set_reg(r, result)
            self._set_zn(result)
            self.flag_carry = carry
            return

        if op is Opcode.INC:
            r = self._reg_index(args[0])
            result = _i32(self._regs[r] + 1)
            self._set_reg(r, result)
            self._set_zn(result)
            return
        if op is Opcode.DEC:
            r = self._reg_index(args[0])
            result = _i32(self._regs[r] - 1)
            self._set_reg(r, result)
            self._set_zn(result)
            return
        if op is Opcode.NOT:
            r = self._reg_index(args[0])
            result = _i32(~self._regs[r])
            self._set_reg(r, result)
            self._set_zn(result)
            self.flag_carry = False
            return
        if op is Opcode.CMP:
            a = self._eval(args[0], ins)
            b = self._eval(args[1], ins)
            self._cmp(a, b)
            return

        # ---- Controle de fluxo ----
        if op is Opcode.JMP:
            self.pc = self._target(args[0], ins)
            return
        if op is Opcode.JZ:
            if self.flag_zero:
                self.pc = self._target(args[0], ins)
            return
        if op is Opcode.JNZ:
            if not self.flag_zero:
                self.pc = self._target(args[0], ins)
            return
        if op is Opcode.JG:
            if (not self.flag_zero) and (not self.flag_neg):
                self.pc = self._target(args[0], ins)
            return
        if op is Opcode.JL:
            if self.flag_neg:
                self.pc = self._target(args[0], ins)
            return
        if op is Opcode.CALL:
            self._push(self.pc, ins)   # empilha endereço de retorno
            self.pc = self._target(args[0], ins)
            return
        if op is Opcode.RET:
            self.pc = self._pop(ins)
            return
        if op is Opcode.HALT:
            self.state = VmState.HALTED
            return

        # ---- Entrada/saída ----
        if op is Opcode.PRINT:
            self._do_print(args[0], ins)
            return
        if op is Opcode.READ:
            self._do_read(args[0], ins)
            return

        raise VmException(VmErrorCode.INVALID_INSTRUCTION,
                          f"instrução inválida '{op.name}'", ins.source_line)

    # ------------------------------------------------------------------
    # ALU
    # ------------------------------------------------------------------
    def _alu(self, op: Opcode, a: int, b: int, ins: Instruction):
        """Retorna (resultado, carry)."""
        if op is Opcode.ADD:
            result = _i32(a + b)
            carry = ((a & UINT_MASK) + (b & UINT_MASK)) > UINT_MASK
            return result, carry
        if op is Opcode.SUB:
            result = _i32(a - b)
            carry = (a & UINT_MASK) < (b & UINT_MASK)   # borrow
            return result, carry
        if op is Opcode.MUL:
            result = _i32(a * b)
            return result, False
        if op is Opcode.DIV:
            if b == 0:
                raise VmException(VmErrorCode.DIVISION_BY_ZERO,
                                  "divisão por zero", ins.source_line)
            result = _i32(_trunc_div(a, b))
            return result, False
        if op is Opcode.AND:
            return _i32(a & b), False
        if op is Opcode.OR:
            return _i32(a | b), False
        if op is Opcode.XOR:
            return _i32(a ^ b), False
        raise VmException(VmErrorCode.INVALID_INSTRUCTION,
                          f"operação ALU inválida '{op.name}'", ins.source_line)

    def _cmp(self, a: int, b: int) -> None:
        result = _i32(a - b)
        self.flag_zero = result == 0
        self.flag_neg = result < 0
        self.flag_carry = (a & UINT_MASK) < (b & UINT_MASK)   # borrow

    def _set_zn(self, result: int) -> None:
        self.flag_zero = result == 0
        self.flag_neg = result < 0

    # ------------------------------------------------------------------
    # Operandos
    # ------------------------------------------------------------------
    def _eval(self, operand: Operand, ins: Instruction) -> int:
        k = operand.kind
        if k is OperandKind.REGISTER:
            return self._regs[operand.register]
        if k is OperandKind.IMMEDIATE:
            return _i32(operand.value)
        if k is OperandKind.MEMORY:
            addr = self._resolve_address(operand, ins)
            return self._read_mem(addr, ins)
        raise VmException(VmErrorCode.INVALID_OPERAND,
                          f"operando inválido '{operand.to_display()}'",
                          ins.source_line)

    def _reg_index(self, operand: Operand) -> int:
        if operand.kind is not OperandKind.REGISTER:
            raise VmException(VmErrorCode.INVALID_OPERAND,
                              "destino deve ser um registrador (R0..R3)")
        return operand.register

    def _resolve_address(self, operand: Operand, ins: Instruction) -> int:
        if operand.kind is not OperandKind.MEMORY:
            raise VmException(VmErrorCode.INVALID_OPERAND,
                              "operando de memória esperado [addr]",
                              ins.source_line)
        if operand.mem_uses_register:
            return self._regs[operand.register]
        return operand.value

    def _target(self, operand: Operand, ins: Instruction) -> int:
        if operand.kind is OperandKind.LABEL:
            # não deveria ocorrer: o assembler resolve rótulos
            raise VmException(VmErrorCode.UNKNOWN_LABEL,
                              f"rótulo inexistente '{operand.label}'",
                              ins.source_line)
        if operand.kind is not OperandKind.IMMEDIATE:
            raise VmException(VmErrorCode.INVALID_OPERAND,
                              "destino de salto inválido", ins.source_line)
        return operand.value

    # ------------------------------------------------------------------
    # Memória
    # ------------------------------------------------------------------
    def _read_mem(self, addr: int, ins: Instruction) -> int:
        if addr < 0 or addr >= self.ram_size:
            raise VmException(
                VmErrorCode.INVALID_MEMORY_ACCESS,
                f"SEGFAULT: leitura fora dos limites da memória "
                f"(endereço {addr}, tamanho {self.ram_size})",
                ins.source_line,
            )
        return self._ram[addr]

    def _write_mem(self, addr: int, value: int, ins: Instruction) -> None:
        if addr < 0 or addr >= self.ram_size:
            raise VmException(
                VmErrorCode.INVALID_MEMORY_ACCESS,
                f"SEGFAULT: escrita fora dos limites da memória "
                f"(endereço {addr}, tamanho {self.ram_size})",
                ins.source_line,
            )
        self._ram[addr] = _i32(value)

    # ------------------------------------------------------------------
    # Pilha
    # ------------------------------------------------------------------
    def _push(self, value: int, ins: Instruction) -> None:
        if self.sp >= self.stack_size:
            raise VmException(VmErrorCode.STACK_OVERFLOW,
                              f"stack overflow (capacidade {self.stack_size})",
                              ins.source_line)
        self._stack[self.sp] = _i32(value)
        self.sp += 1

    def _pop(self, ins: Instruction) -> int:
        if self.sp <= 0:
            raise VmException(VmErrorCode.STACK_UNDERFLOW,
                              "stack underflow (pilha vazia)",
                              ins.source_line)
        self.sp -= 1
        return self._stack[self.sp]

    # ------------------------------------------------------------------
    # Registradores
    # ------------------------------------------------------------------
    def _set_reg(self, index: int, value: int) -> None:
        self._regs[index] = _i32(value)

    def get_register(self, index: int) -> int:
        return self._regs[index]

    def set_register(self, index: int, value: int) -> None:
        self._regs[index] = _i32(value)

    # ------------------------------------------------------------------
    # I/O
    # ------------------------------------------------------------------
    def _do_print(self, operand: Operand, ins: Instruction) -> None:
        value = self._eval(operand, ins)
        text = str(value)
        self.output_log.append(text)
        if self.on_output is not None:
            self.on_output(text)

    def _do_read(self, operand: Operand, ins: Instruction) -> None:
        value: Optional[int] = None
        if self.input_queue:
            value = self.input_queue.popleft()
        elif self.input_provider is not None:
            value = self.input_provider()
        if value is None:
            raise VmException(VmErrorCode.INPUT_MISSING,
                              "READ: nenhum dado de entrada disponível",
                              ins.source_line)
        self._set_reg(self._reg_index(operand), _i32(int(value)))

    # ------------------------------------------------------------------
    # Erros
    # ------------------------------------------------------------------
    def _fail(self, code: VmErrorCode, message: str,
              ins: Optional[Instruction]) -> StepResult:
        err = VmError(
            code=code,
            message=message,
            pc=self.pc,
            source_line=ins.source_line if ins else -1,
            cycle=self.cycles,
            instruction_text=ins.disassemble() if ins else None,
        )
        self.last_error = err
        self.state = VmState.ERROR
        if self.on_error is not None:
            self.on_error(err)
        return StepResult.ERROR

    # ------------------------------------------------------------------
    # Snapshot para UI
    # ------------------------------------------------------------------
    def current_source_line(self) -> int:
        if 0 <= self.pc < len(self.program):
            return self.program[self.pc].source_line
        return -1

    def current_address(self) -> int:
        if 0 <= self.pc < len(self.program):
            return self.pc
        return -1

    def stack_contents(self) -> List[int]:
        return list(self._stack[:self.sp])

    def ram_contents(self) -> List[int]:
        return list(self._ram)

    def snapshot(self) -> MachineSnapshot:
        return MachineSnapshot(
            registers=list(self._regs),
            pc=self.pc,
            sp=self.sp,
            flag_zero=self.flag_zero,
            flag_carry=self.flag_carry,
            flag_neg=self.flag_neg,
            stack=self.stack_contents(),
            ram=self.ram_contents(),
            cycles=self.cycles,
            max_cycles=self.max_cycles,
            state=self.state.name,
            current_source_line=self.current_source_line(),
            current_address=self.current_address(),
            last_error=str(self.last_error) if self.last_error else None,
            output_count=len(self.output_log),
        )

    @property
    def ram(self) -> List[int]:
        return list(self._ram)
