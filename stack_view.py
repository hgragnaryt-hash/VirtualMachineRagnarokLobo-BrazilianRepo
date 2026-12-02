"""Visualização da pilha (call / operand stack)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import List


class StackView(tk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)

        header = ttk.Frame(self)
        header.pack(side="top", fill="x")
        ttk.Label(header, text="Pilha (Stack)", font=("Segoe UI", 9, "bold")).pack(side="left", padx=4, pady=2)
        self.depth_var = tk.StringVar(value="SP=0")
        ttk.Label(header, textvariable=self.depth_var).pack(side="right", padx=4)

        body = ttk.Frame(self)
        body.pack(side="top", fill="both", expand=True)

        self.listbox = tk.Listbox(body, font=("Consolas", 10),
                                  highlightthickness=1, highlightbackground="#CCCCCC",
                                  activestyle="none")
        self.listbox.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.listbox.yview)
        sb.pack(side="right", fill="y")
        self.listbox.configure(yscrollcommand=sb.set)

        # indica o topo no rodapé
        self.top_var = tk.StringVar(value="(vazia)")
        ttk.Label(self, textvariable=self.top_var, anchor="w").pack(side="bottom", fill="x", padx=4)

    def update_stack(self, stack: List[int], sp: int) -> None:
        self.listbox.delete(0, "end")
        self.depth_var.set(f"SP={sp}")
        # topo no topo da lista (último empurrado primeiro)
        for idx, value in reversed(list(enumerate(stack))):
            marker = " <topo" if idx == len(stack) - 1 else ""
            self.listbox.insert("end", f"[{idx}] {value}{marker}")
        if stack:
            self.top_var.set(f"topo: {stack[-1]}")
        else:
            self.top_var.set("(vazia)")
