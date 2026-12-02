"""Janela principal da aplicação VM (Tkinter)."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from vm import Assembler, VirtualMachine, VmState, StepResult
from vm.errors import VmError
from examples import EXAMPLES

from .code_editor import CodeEditor
from .console import Console
from .registers_view import RegistersView
from .ram_view import RamView
from .stack_view import StackView
from .input_box import ask_int

APP_TITLE = "Máquina Virtual — Assembly Simplificado"
DEFAULT_RAM_SIZE = 256
DEFAULT_STACK_SIZE = 256
DEFAULT_MAX_CYCLES = 1_000_000


class MainApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(APP_TITLE)
        root.geometry("1280x800")
        root.minsize(1000, 650)

        self.assembler = Assembler()
        self.vm = VirtualMachine(
            ram_size=DEFAULT_RAM_SIZE,
            stack_size=DEFAULT_STACK_SIZE,
            max_cycles=DEFAULT_MAX_CYCLES,
        )

        self._after_id: Optional[str] = None
        self._assembled_source: Optional[str] = None
        self._current_file: Optional[str] = None

        # estado dos controles
        self.speed_ms = tk.DoubleVar(value=100)
        self.ram_size_var = tk.IntVar(value=DEFAULT_RAM_SIZE)
        self.max_cycles_var = tk.IntVar(value=DEFAULT_MAX_CYCLES)
        self.stack_size_var = tk.IntVar(value=DEFAULT_STACK_SIZE)

        self._build_ui()

        # callbacks da VM (não concedem acesso ao SO; apenas observam)
        self.vm.on_output = self._on_vm_output
        self.vm.on_error = self._on_vm_error
        self.vm.input_provider = self._provide_input

        # carrega primeiro exemplo
        if EXAMPLES:
            self._load_example(0)

        self._update_ui()

    # ==================================================================
    # Construção da UI
    # ==================================================================
    def _build_ui(self) -> None:
        self._build_toolbar()

        body = tk.PanedWindow(self.root, orient=tk.HORIZONTAL, sashrelief=tk.RAISED, sashwidth=6)
        body.pack(side="top", fill="both", expand=True)

        # ---- editor ----
        left = ttk.Frame(body)
        editor_header = ttk.Frame(left)
        editor_header.pack(side="top", fill="x")
        ttk.Label(editor_header, text="Editor de código",
                  font=("Segoe UI", 9, "bold")).pack(side="left", padx=4, pady=2)
        ttk.Label(editor_header, text="(; comentário  •  nome: rótulo  •  R0..R3  •  [addr] memória)",
                  foreground="#777777").pack(side="right", padx=4)

        self.editor = CodeEditor(left)
        self.editor.pack(side="top", fill="both", expand=True)
        body.add(left, minsize=380, stretch="always")

        # ---- direita: inspetor + console ----
        right = tk.PanedWindow(body, orient=tk.VERTICAL, sashrelief=tk.RAISED, sashwidth=6)
        body.add(right, minsize=420, stretch="always")

        inspector = tk.PanedWindow(right, orient=tk.VERTICAL, sashrelief=tk.RAISED, sashwidth=6)

        top_row = tk.PanedWindow(inspector, orient=tk.HORIZONTAL, sashrelief=tk.RAISED, sashwidth=6)
        self.registers = RegistersView(top_row)
        top_row.add(self.registers, minsize=240, stretch="always")
        self.stack_view = StackView(top_row)
        top_row.add(self.stack_view, minsize=200, stretch="always")
        inspector.add(top_row, minsize=200, stretch="always")

        self.ram_view = RamView(inspector)
        self.ram_view.set_size(DEFAULT_RAM_SIZE)
        inspector.add(self.ram_view, minsize=200, stretch="always")

        right.add(inspector, minsize=260, stretch="always")

        self.console = Console(right)
        right.add(self.console, minsize=120, stretch="always")

        # ---- barra de status ----
        self.status_var = tk.StringVar(value="Pronto.")
        status = ttk.Frame(self.root)
        status.pack(side="bottom", fill="x")
        ttk.Separator(status, orient=tk.HORIZONTAL).pack(side="top", fill="x")
        ttk.Label(status, textvariable=self.status_var, anchor="w").pack(side="left", padx=6, pady=3)

    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self.root)
        bar.pack(side="top", fill="x", padx=4, pady=4)

        def btn(text, cmd, **kw):
            b = ttk.Button(bar, text=text, command=cmd, **kw)
            b.pack(side="left", padx=2)
            return b

        btn("Montar", self._on_assemble)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side="left", fill="y", padx=4)

        self.btn_run = btn("▶ Run", self._on_run)
        self.btn_step = btn("⏭ Step", self._on_step)
        self.btn_pause = btn("⏸ Pause", self._on_pause)
        self.btn_stop = btn("⏹ Parar", self._on_stop)
        self.btn_reset = btn("↺ Reset", self._on_reset)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side="left", fill="y", padx=4)

        btn("Abrir", self._on_open)
        btn("Salvar", self._on_save)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side="left", fill="y", padx=4)

        # exemplos
        ttk.Label(bar, text="Exemplo:").pack(side="left", padx=(4, 2))
        self.examples_combo = ttk.Combobox(
            bar, state="readonly", width=34,
            values=[e.name for e in EXAMPLES],
        )
        self.examples_combo.pack(side="left", padx=2)
        self.examples_combo.bind("<<ComboboxSelected>>", self._on_example_selected)

        ttk.Separator(bar, orient=tk.VERTICAL).pack(side="left", fill="y", padx=4)

        # velocidade
        ttk.Label(bar, text="Velocidade:").pack(side="left", padx=(4, 2))
        self.speed_scale = ttk.Scale(
            bar, from_=0, to=1000, orient=tk.HORIZONTAL, length=140,
            variable=self.speed_ms, command=self._on_speed_changed,
        )
        self.speed_scale.pack(side="left", padx=2)
        self.speed_label = ttk.Label(bar, text="100 ms", width=8)
        self.speed_label.pack(side="left")

        ttk.Separator(bar, orient=tk.VERTICAL).pack(side="left", fill="y", padx=4)

        # RAM
        ttk.Label(bar, text="RAM:").pack(side="left", padx=(4, 2))
        self.ram_spin = ttk.Spinbox(bar, from_=16, to=65536, increment=16,
                                    textvariable=self.ram_size_var, width=8,
                                    command=self._on_ram_size_changed)
        self.ram_spin.pack(side="left", padx=2)
        self.ram_spin.bind("<Return>", lambda e: self._on_ram_size_changed())

        # max ciclos
        ttk.Label(bar, text="Max ciclos:").pack(side="left", padx=(8, 2))
        self.cycles_spin = ttk.Spinbox(bar, from_=1, to=100_000_000, increment=1000,
                                       textvariable=self.max_cycles_var, width=10,
                                       command=self._on_max_cycles_changed)
        self.cycles_spin.pack(side="left", padx=2)
        self.cycles_spin.bind("<Return>", lambda e: self._on_max_cycles_changed())

    # ==================================================================
    # Montagem (assembler)
    # ==================================================================
    def _on_assemble(self) -> None:
        self._stop_scheduling()
        self._assemble()

    def _ensure_assembled(self) -> bool:
        src = self.editor.get_text()
        if self._assembled_source != src or not self.vm.program:
            return self._assemble()
        return True

    def _assemble(self) -> bool:
        src = self.editor.get_text()
        result = self.assembler.assemble(src)

        if not result.success:
            self.console.log_error("Falha na montagem:")
            for e in result.errors:
                self.console.log_error(f"  {e}")
            self.status_var.set(f"Erro de montagem: {len(result.errors)} problema(s).")
            return False

        # aplica configuração de hardware antes de carregar
        self._apply_hardware_config()

        self.vm.load_program(result.instructions)
        self._assembled_source = src

        self.ram_view.set_size(self.vm.ram_size)
        self.ram_view.update_memory(self.vm.ram_contents())

        self.console.log_ok(
            f"Montado com sucesso: {len(result.instructions)} instrução(ões), "
            f"{len(result.labels)} rótulo(s)."
        )
        self.status_var.set(f"Montado: {len(result.instructions)} instruções. Pronto.")
        self._update_ui()
        return True

    # ==================================================================
    # Controles de execução
    # ==================================================================
    def _on_run(self) -> None:
        if not self._ensure_assembled():
            return
        if self.vm.state in (VmState.HALTED, VmState.ERROR):
            return
        self.vm.run()
        self.status_var.set("Executando...")
        self._schedule_tick()

    def _on_step(self) -> None:
        if not self._ensure_assembled():
            return
        self._stop_scheduling()
        if self.vm.state is VmState.RUNNING:
            self.vm.pause()
        result = self.vm.step()
        self._update_ui()
        self._report_result(result)

    def _on_pause(self) -> None:
        self._stop_scheduling()
        self.vm.pause()
        self.status_var.set("Pausado.")
        self._update_ui()

    def _on_stop(self) -> None:
        """Parada imediata."""
        self._stop_scheduling()
        self.vm.stop()
        self.status_var.set("Parado.")
        self._update_ui()

    def _on_reset(self) -> None:
        self._stop_scheduling()
        self.vm.reset()
        self.editor.set_current_line(None)
        self.status_var.set("Reset.")
        self._update_ui()

    # ---- agendamento cooperativo (Tkinter, single-thread) ----
    def _schedule_tick(self) -> None:
        delay = max(0, int(self.speed_ms.get()))
        self._after_id = self.root.after(delay, self._tick)

    def _tick(self) -> None:
        self._after_id = None
        if self.vm.state is not VmState.RUNNING:
            return
        result = self.vm.step()
        self._update_ui()
        if result is StepResult.OK and self.vm.state is VmState.RUNNING:
            self._schedule_tick()
        else:
            self._report_result(result)

    def _stop_scheduling(self) -> None:
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _report_result(self, result: StepResult) -> None:
        if result is StepResult.HALTED:
            self.console.log_ok("HALT: programa finalizado.")
            self.status_var.set("HALT.")
        elif result is StepResult.ERROR and self.vm.last_error is not None:
            self.console.log_error(str(self.vm.last_error))
            self.status_var.set(f"Erro: {self.vm.last_error.code.name}")
        else:
            self.status_var.set("OK.")

    # ==================================================================
    # Callbacks da VM
    # ==================================================================
    def _on_vm_output(self, text: str) -> None:
        self.console.log_output(text)

    def _on_vm_error(self, err: VmError) -> None:
        # o erro também é registrado no console via _report_result
        pass

    def _provide_input(self) -> Optional[int]:
        """Chamado pela VM quando READ precisa de dado e a fila está vazia."""
        return ask_int(self.root, "Entrada (READ / IN)", "Digite um inteiro:")

    # ==================================================================
    # Configuração de hardware
    # ==================================================================
    def _apply_hardware_config(self) -> None:
        try:
            ram = max(1, int(self.ram_size_var.get()))
        except (ValueError, tk.TclError):
            ram = DEFAULT_RAM_SIZE
        try:
            stack = max(1, int(self.stack_size_var.get()))
        except (ValueError, tk.TclError):
            stack = DEFAULT_STACK_SIZE
        try:
            cycles = max(1, int(self.max_cycles_var.get()))
        except (ValueError, tk.TclError):
            cycles = DEFAULT_MAX_CYCLES

        self.vm.set_ram_size(ram)
        self.vm.set_stack_size(stack)
        self.vm.set_max_cycles(cycles)
        self.ram_size_var.set(ram)
        self.max_cycles_var.set(cycles)

    def _on_ram_size_changed(self) -> None:
        self._stop_scheduling()
        try:
            size = max(1, int(self.ram_size_var.get()))
        except (ValueError, tk.TclError):
            return
        self.vm.set_ram_size(size)
        self.ram_view.set_size(size)
        self.ram_view.update_memory(self.vm.ram_contents())
        self._assembled_source = None     # força remontagem
        self._update_ui()

    def _on_max_cycles_changed(self) -> None:
        try:
            cycles = max(1, int(self.max_cycles_var.get()))
        except (ValueError, tk.TclError):
            return
        self.vm.set_max_cycles(cycles)
        self._update_ui()

    def _on_speed_changed(self, _value) -> None:
        ms = int(self.speed_ms.get())
        self.speed_label.configure(text=f"{ms} ms")

    # ==================================================================
    # Exemplos
    # ==================================================================
    def _on_example_selected(self, _event) -> None:
        idx = self.examples_combo.current()
        if idx >= 0:
            self._load_example(idx)

    def _load_example(self, index: int) -> None:
        if not (0 <= index < len(EXAMPLES)):
            return
        example = EXAMPLES[index]
        self._stop_scheduling()
        self.editor.set_text(example.source)
        self.examples_combo.current(index)
        self._assembled_source = None
        self.vm.reset()
        self.vm.program = []          # exemplo ainda não montado
        self.editor.set_current_line(None)
        self.status_var.set(f"Exemplo carregado: {example.name}")
        self._update_ui()

    # ==================================================================
    # Arquivo .vm / .asm
    # ==================================================================
    def _on_open(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Abrir programa",
            filetypes=[("VM assembly", "*.vm *.asm"), ("Todos os arquivos", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except OSError as ex:
            messagebox.showerror(APP_TITLE, f"Não foi possível abrir:\n{ex}", parent=self.root)
            return
        self._stop_scheduling()
        self.editor.set_text(content)
        self._assembled_source = None
        self.vm.reset()
        self.vm.program = []          # arquivo ainda não montado
        self._current_file = path
        self.root.title(f"{APP_TITLE} — {os.path.basename(path)}")
        self.status_var.set(f"Aberto: {os.path.basename(path)}")
        self._update_ui()

    def _on_save(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Salvar programa",
            defaultextension=".vm",
            filetypes=[("VM assembly", "*.vm *.asm"), ("Todos os arquivos", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.editor.get_text())
        except OSError as ex:
            messagebox.showerror(APP_TITLE, f"Não foi possível salvar:\n{ex}", parent=self.root)
            return
        self._current_file = path
        self.root.title(f"{APP_TITLE} — {os.path.basename(path)}")
        self.status_var.set(f"Salvo: {os.path.basename(path)}")

    # ==================================================================
    # Atualização da UI
    # ==================================================================
    def _update_ui(self) -> None:
        snap = self.vm.snapshot()

        self.registers.update_state(
            registers=snap.registers,
            pc=snap.pc,
            sp=snap.sp,
            flag_zero=snap.flag_zero,
            flag_carry=snap.flag_carry,
            flag_neg=snap.flag_neg,
            state=snap.state,
            cycles=snap.cycles,
            max_cycles=snap.max_cycles,
        )

        self.stack_view.update_stack(snap.stack, snap.sp)
        self.ram_view.update_memory(snap.ram)

        # destaque da linha atual no editor
        if snap.state in ("RUNNING", "PAUSED", "IDLE", "STOPPED"):
            line = snap.current_source_line
            self.editor.set_current_line(line if line > 0 else None)
        else:
            self.editor.set_current_line(None)

        self._update_buttons(snap.state)

    def _update_buttons(self, state: str) -> None:
        running = state == "RUNNING"
        self.btn_run.configure(state="disabled" if running else "normal")
        self.btn_pause.configure(state="normal" if running else "disabled")

    def run(self) -> None:
        self.root.mainloop()
