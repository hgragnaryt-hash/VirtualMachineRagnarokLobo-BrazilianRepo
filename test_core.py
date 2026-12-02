"""Testes do núcleo da VM (assembler + máquina). Executa sem Tkinter."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vm import Assembler, VirtualMachine, VmState, StepResult, VmErrorCode  # noqa: E402
from examples import EXAMPLES  # noqa: E402


def run_program(source: str, ram_size: int = 256, max_cycles: int = 1_000_000,
                inputs=None):
    """Monta, executa até HALT/erro; retorna (vm, outputs)."""
    asm = Assembler()
    result = asm.assemble(source)
    assert result.success, f"montagem falhou: {result.errors}"
    vm = VirtualMachine(ram_size=ram_size, max_cycles=max_cycles)
    if inputs:
        vm.input_queue.extend(inputs)
    outputs = []
    vm.on_output = outputs.append
    vm.load_program(result.instructions)
    vm.run()
    # loop de execução
    while vm.state is VmState.RUNNING:
        r = vm.step()
        if r is not StepResult.OK:
            break
    return vm, outputs


class TestAssembler(unittest.TestCase):
    def test_comments_labels_case_and_aliases(self):
        src = """
        ; comentário inteiro
        MOV r0, 5      ; comentário ao final
        Start:
            JMP start   ; label case-insensitive
            OUT r0      ; alias de PRINT
            IN r1       ; alias de READ
            JE Start    ; alias de JZ
            JNE Start   ; alias de JNZ
            HALT
        """
        res = Assembler().assemble(src)
        self.assertTrue(res.success, res.errors)
        self.assertIn("start", res.labels)
        opnames = [i.opcode.name for i in res.instructions]
        self.assertIn("PRINT", opnames)
        self.assertIn("READ", opnames)
        self.assertIn("JZ", opnames)
        self.assertIn("JNZ", opnames)

    def test_unknown_label(self):
        res = Assembler().assemble("JMP naoexiste\nHALT")
        self.assertFalse(res.success)
        self.assertTrue(any("rótulo inexistente" in e.message for e in res.errors))

    def test_invalid_instruction(self):
        res = Assembler().assemble("FOOBAR R0, 1\nHALT")
        self.assertFalse(res.success)
        self.assertTrue(any("instrução inválida" in e.message for e in res.errors))
        self.assertEqual(res.errors[0].line, 1)

    def test_wrong_operand_count(self):
        res = Assembler().assemble("ADD R0\nHALT")
        self.assertFalse(res.success)

    def test_error_line_number(self):
        src = "NOP\nNOP\nBOGUS\nHALT"
        res = Assembler().assemble(src)
        self.assertFalse(res.success)
        self.assertTrue(any(e.line == 3 for e in res.errors))

    def test_number_formats(self):
        res = Assembler().assemble("MOV R0, 0x1A\nMOV R1, 0b101\nMOV R2, -7\nMOV R3, +9\nHALT")
        self.assertTrue(res.success, res.errors)
        vals = [i.operands[1].value for i in res.instructions if i.opcode.name == "MOV"]
        self.assertEqual(vals, [0x1A, 0b101, -7, 9])

    def test_memory_operands(self):
        res = Assembler().assemble("LOAD R0, [10]\nSTORE [R1], R0\nLOAD R2, [R3]\nHALT")
        self.assertTrue(res.success, res.errors)

    def test_label_with_instruction_same_line(self):
        res = Assembler().assemble("start: MOV R0, 1\nJMP start\nHALT")
        self.assertTrue(res.success, res.errors)
        self.assertEqual(res.labels["start"], 0)


class TestDataMemory(unittest.TestCase):
    def test_mov_load_store(self):
        vm, _ = run_program("""
            MOV R0, 42
            STORE [100], R0
            MOV R1, 0
            LOAD R1, [100]
            HALT
        """)
        self.assertEqual(vm.get_register(1), 42)
        self.assertEqual(vm.ram[100], 42)

    def test_register_indirect_addressing(self):
        vm, _ = run_program("""
            MOV R1, 5
            MOV R0, 77
            STORE [R1], R0     ; RAM[5] = 77
            MOV R2, 0
            LOAD R2, [R1]      ; R2 = RAM[R1=5]
            HALT
        """)
        self.assertEqual(vm.ram[5], 77)
        self.assertEqual(vm.get_register(2), 77)

    def test_out_of_bounds_read(self):
        vm, _ = run_program("LOAD R0, [9999]\nHALT", ram_size=256)
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.INVALID_MEMORY_ACCESS)

    def test_out_of_bounds_write(self):
        vm, _ = run_program("STORE [-1], 5\nHALT", ram_size=256)
        # -1 como endereço constante -> erro de montagem? -1 é immediate válido em mem
        # o erro de runtime ocorre na execução
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.INVALID_MEMORY_ACCESS)

    def test_ram_size_configurable(self):
        vm, _ = run_program("MOV R0, 1\nSTORE [15], R0\nHALT", ram_size=16)
        self.assertEqual(len(vm.ram), 16)
        self.assertEqual(vm.ram[15], 1)


class TestArithmeticLogic(unittest.TestCase):
    def test_add_sub_mul_div(self):
        vm, _ = run_program("""
            MOV R0, 6
            ADD R0, 4      ; 10
            SUB R0, 3      ; 7
            MUL R0, 3      ; 21
            DIV R0, 4      ; 5 (truncado)
            HALT
        """)
        self.assertEqual(vm.get_register(0), 5)

    def test_division_by_zero(self):
        vm, _ = run_program("MOV R0, 1\nDIV R0, 0\nHALT")
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.DIVISION_BY_ZERO)

    def test_div_truncation_negative(self):
        vm, _ = run_program("MOV R0, -7\nDIV R0, 2\nHALT")
        self.assertEqual(vm.get_register(0), -3)  # truncado em direção a zero

    def test_inc_dec(self):
        vm, _ = run_program("MOV R0, 5\nINC R0\nINC R0\nDEC R0\nHALT")
        self.assertEqual(vm.get_register(0), 6)

    def test_logic_and_or_xor_not(self):
        vm, _ = run_program("""
            MOV R0, 0b1100
            MOV R1, 0b1010
            AND R0, R1     ; 1000 = 8
            OR R1, 0b0001  ; 1011 = 11
            XOR R0, R1     ; ...
            HALT
        """)
        # após AND R0=8; OR R1=11; XOR R0,R1 -> 8^11 = 3
        self.assertEqual(vm.get_register(0), 3)
        vm2, _ = run_program("MOV R0, 0\nNOT R0\nHALT")
        self.assertEqual(vm2.get_register(0), -1)

    def test_flags_zero_neg_carry(self):
        vm, _ = run_program("MOV R0, 0\nCMP R0, 0\nHALT")
        self.assertTrue(vm.flag_zero)
        self.assertFalse(vm.flag_neg)

        vm, _ = run_program("MOV R0, 1\nMOV R1, 2\nCMP R0, R1\nHALT")
        self.assertTrue(vm.flag_neg)      # 1 - 2 < 0
        self.assertFalse(vm.flag_zero)
        self.assertTrue(vm.flag_carry)    # borrow

        vm, _ = run_program("MOV R0, 2\nMOV R1, 1\nCMP R0, R1\nHALT")
        self.assertFalse(vm.flag_neg)     # 2 - 1 > 0
        self.assertFalse(vm.flag_zero)
        self.assertFalse(vm.flag_carry)

    def test_carry_add_unsigned(self):
        # -1 (0xFFFFFFFF) + 1 -> 0x100000000: carry-out unsigned = 1, result 0
        vm, _ = run_program("MOV R0, -1\nADD R0, 1\nHALT")
        self.assertEqual(vm.get_register(0), 0)
        self.assertTrue(vm.flag_carry)
        self.assertTrue(vm.flag_zero)

    def test_add_signed_wrap_no_unsigned_carry(self):
        # INT_MAX + 1 -> INT_MIN (wrap), sem carry-out unsigned
        vm, _ = run_program("MOV R0, 2147483647\nADD R0, 1\nHALT")
        self.assertEqual(vm.get_register(0), -2147483648)

    def test_32bit_wrap(self):
        vm, _ = run_program("MOV R0, 2147483647\nADD R0, 5\nHALT")
        self.assertEqual(vm.get_register(0), -2147483644)


class TestControlFlow(unittest.TestCase):
    def test_unconditional_jmp(self):
        vm, out = run_program("""
            JMP skip
            PRINT 999
        skip:
            PRINT 1
            HALT
        """)
        self.assertEqual(out, ["1"])

    def test_conditional_jz_jnz(self):
        vm, out = run_program("""
            MOV R0, 0
            CMP R0, 0
            JZ zero
            PRINT 999
        zero:
            PRINT 0
            MOV R0, 1
            CMP R0, 0
            JNZ notzero
            PRINT 888
        notzero:
            PRINT 1
            HALT
        """)
        self.assertEqual(out, ["0", "1"])

    def test_jg_jl(self):
        vm, out = run_program("""
            MOV R0, 10
            MOV R1, 3
            CMP R0, R1
            JG greater      ; 10 > 3
            PRINT 999
        greater:
            PRINT 1
            CMP R1, R0
            JL less         ; 3 < 10
            PRINT 888
        less:
            PRINT 2
            HALT
        """)
        self.assertEqual(out, ["1", "2"])

    def test_call_ret_preserves_return_address(self):
        vm, out = run_program("""
            MOV R0, 1
            CALL sub
            PRINT R0       ; após retorno
            HALT
        sub:
            MOV R0, 99
            RET
        """)
        self.assertEqual(out, ["99"])

    def test_nested_calls(self):
        vm, out = run_program("""
            CALL a
            PRINT 3
            HALT
        a:
            CALL b
            PRINT 2
            RET
        b:
            PRINT 1
            RET
        """)
        self.assertEqual(out, ["1", "2", "3"])

    def test_ret_underflow(self):
        vm, _ = run_program("RET\nHALT")
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.STACK_UNDERFLOW)

    def test_invalid_pc_runs_off_end(self):
        # sem HALT -> PC sai dos limites
        vm, _ = run_program("NOP")
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.PC_OUT_OF_RANGE)


class TestStack(unittest.TestCase):
    def test_push_pop_lifo(self):
        vm, out = run_program("""
            PUSH 111
            PUSH 222
            PUSH 333
            POP R0
            PRINT R0
            POP R0
            PRINT R0
            POP R0
            PRINT R0
            HALT
        """)
        self.assertEqual(out, ["333", "222", "111"])
        self.assertEqual(vm.sp, 0)

    def test_pop_underflow(self):
        vm, _ = run_program("POP R0\nHALT")
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.STACK_UNDERFLOW)

    def test_stack_overflow(self):
        # loop infinito empilhando -> overflow antes de ciclos
        src = """
        loop:
            PUSH 1
            JMP loop
        """
        vm, _ = run_program(src, max_cycles=10_000_000)
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.STACK_OVERFLOW)


class TestSandboxAndLimits(unittest.TestCase):
    def test_cycle_limit(self):
        src = """
        loop:
            JMP loop
        """
        vm, _ = run_program(src, max_cycles=1000)
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.CYCLE_LIMIT_EXCEEDED)
        self.assertEqual(vm.cycles, 1000)

    def test_no_filesystem_or_process_instructions(self):
        # qualquer mnemônico desconhecido é rejeitado na montagem
        for evil in ("EXEC", "SYSTEM", "SHELL", "OPEN", "READFILE", "WRITEFILE", "SOCKET"):
            res = Assembler().assemble(f"{evil} R0\nHALT")
            self.assertFalse(res.success, evil)

    def test_division_by_zero_isolated(self):
        # erro não propaga exceção não tratada; VM entra em ERROR
        vm, _ = run_program("MOV R0, 1\nDIV R0, 0\nHALT")
        self.assertEqual(vm.state, VmState.ERROR)


class TestIO(unittest.TestCase):
    def test_print(self):
        vm, out = run_program("MOV R0, 42\nPRINT R0\nPRINT 7\nPRINT [0]\nHALT")
        self.assertEqual(out, ["42", "7", "0"])
        self.assertEqual(vm.output_log, ["42", "7", "0"])

    def test_out_alias(self):
        vm, out = run_program("OUT 5\nHALT")
        self.assertEqual(out, ["5"])

    def test_read_from_queue(self):
        vm, out = run_program("""
            READ R0
            READ R1
            ADD R0, R1
            PRINT R0
            HALT
        """, inputs=[3, 4])
        self.assertEqual(out, ["7"])

    def test_read_alias_in(self):
        vm, out = run_program("IN R0\nPRINT R0\nHALT", inputs=[11])
        self.assertEqual(out, ["11"])

    def test_read_missing_input(self):
        vm, _ = run_program("READ R0\nHALT")
        self.assertEqual(vm.state, VmState.ERROR)
        self.assertEqual(vm.last_error.code, VmErrorCode.INPUT_MISSING)


class TestExamples(unittest.TestCase):
    def test_all_examples_assemble_and_run(self):
        for ex in EXAMPLES:
            with self.subTest(example=ex.name):
                res = Assembler().assemble(ex.source)
                self.assertTrue(res.success, f"{ex.name}: {res.errors}")

    def test_contagem_example_outputs_1_to_10(self):
        ex = next(e for e in EXAMPLES if e.name.startswith("Contagem"))
        _, out = run_program(ex.source)
        self.assertEqual(out, [str(i) for i in range(1, 11)])

    def test_fatorial_example_outputs_5040(self):
        ex = next(e for e in EXAMPLES if e.name.startswith("Fatorial"))
        _, out = run_program(ex.source)
        self.assertIn("5040", out)   # 7! = 5040

    def test_subrotinas_example_outputs_45(self):
        ex = next(e for e in EXAMPLES if e.name.startswith("Sub-rotinas"))
        _, out = run_program(ex.source)
        self.assertEqual(out, ["45"])


class TestResetAndCycles(unittest.TestCase):
    def test_reset_restores_state(self):
        vm, _ = run_program("MOV R0, 5\nPUSH 9\nSTORE [0], R0\nHALT")
        self.assertNotEqual(vm.get_register(0), 0)
        vm.reset()
        self.assertEqual(vm.get_register(0), 0)
        self.assertEqual(vm.sp, 0)
        self.assertEqual(vm.pc, 0)
        self.assertEqual(vm.cycles, 0)
        self.assertEqual(vm.ram[0], 0)
        self.assertEqual(vm.state, VmState.IDLE)

    def test_nop(self):
        vm, _ = run_program("NOP\nNOP\nNOP\nHALT")
        self.assertEqual(vm.state, VmState.HALTED)
        self.assertEqual(vm.cycles, 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
