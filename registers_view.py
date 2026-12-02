"""Painel de registradores e flags."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk


class RegistersView(tk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)

        reg_box = ttk.LabelFrame(self, text="Registradores")
        reg_box.pack(side="top", fill="x", padx=4, pady=4)

        self.reg_tree = ttk.Treeview(reg_box, columns=("name", "dec", "hex"),
                                     show="headings", height=6)
        self.reg_tree.heading("name", text="Reg")
        self.reg_tree.heading("dec", text="Decimal")
        self.reg_tree.heading("hex", text="Hex")
        self.reg_tree.column("name", width=70, anchor="w")
        self.reg_tree.column("dec", width=110, anchor="e")
        self.reg_tree.column("hex", width=110, anchor="e")
        self.reg_tree.pack(side="top", fill="x", padx=4, pady=4)

        self._reg_items = {}
        for name in ("R0", "R1", "R2", "R3", "PC", "SP"):
            iid = self.reg_tree.insert("", "end", values=(name, 0, "0x00000000"))
            self._reg_items[name] = iid

        flag_box = ttk.LabelFrame(self, text="Flags")
        flag_box.pack(side="top", fill="x", padx=4, pady=4)

        self.flag_zero = tk.BooleanVar(value=False)
        self.flag_carry = tk.BooleanVar(value=False)
        self.flag_neg = tk.BooleanVar(value=False)

        self._flag_widgets = []
        for label, var in (("ZERO (Z)", self.flag_zero),
                           ("CARRY (C)", self.flag_carry),
                           ("NEG (N)", self.flag_neg)):
            cb = ttk.Checkbutton(flag_box, text=label, variable=var, state="disabled")
            cb.pack(side="left", padx=8, pady=4)
            self._flag_widgets.append(cb)

        # estado + ciclos
        info_box = ttk.Frame(self)
        info_box.pack(side="top", fill="x", padx=4, pady=4)
        self.state_var = tk.StringVar(value="IDLE")
        self.cycles_var = tk.StringVar(value="Ciclos: 0 / 0")
        ttk.Label(info_box, textvariable=self.state_var, font=("Segoe UI", 9, "bold")).pack(side="left")
        ttk.Label(info_box, textvariable=self.cycles_var).pack(side="right")

    def update_state(self, registers, pc: int, sp: int,
                     flag_zero: bool, flag_carry: bool, flag_neg: bool,
                     state: str, cycles: int, max_cycles: int) -> None:
        values = {
            "R0": registers[0], "R1": registers[1], "R2": registers[2], "R3": registers[3],
            "PC": pc, "SP": sp,
        }
        for name, val in values.items():
            iid = self._reg_items[name]
            self.reg_tree.item(iid, values=(name, val, f"0x{(val & 0xFFFFFFFF):08X}"))
        self.flag_zero.set(flag_zero)
        self.flag_carry.set(flag_carry)
        self.flag_neg.set(flag_neg)
        self.state_var.set(state)
        self.cycles_var.set(f"Ciclos: {cycles} / {max_cycles}")
