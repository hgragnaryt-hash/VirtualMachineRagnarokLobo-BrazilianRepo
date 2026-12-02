"""Grade da memória RAM (endereço / valor / hex)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import List, Optional


class RamView(tk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)

        header = ttk.Frame(self)
        header.pack(side="top", fill="x")
        ttk.Label(header, text="Memória RAM", font=("Segoe UI", 9, "bold")).pack(side="left", padx=4, pady=2)
        self.search_var = tk.StringVar()
        ent = ttk.Entry(header, textvariable=self.search_var, width=10)
        ent.pack(side="right", padx=4, pady=2)
        ttk.Label(header, text="ir p/ end.:").pack(side="right")
        ent.bind("<Return>", lambda e: self._goto_address())

        body = ttk.Frame(self)
        body.pack(side="top", fill="both", expand=True)

        self.tree = ttk.Treeview(body, columns=("addr", "dec", "hex"),
                                 show="headings")
        self.tree.heading("addr", text="End.")
        self.tree.heading("dec", text="Valor")
        self.tree.heading("hex", text="Hex")
        self.tree.column("addr", width=70, anchor="e")
        self.tree.column("dec", width=90, anchor="e")
        self.tree.column("hex", width=100, anchor="e")
        self.tree.pack(side="left", fill="both", expand=True)

        sb = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)

        self.tree.tag_configure("nonzero", foreground="#1565C0")
        self.tree.tag_configure("changed", background="#FFF3C4")

        self._iids: List[str] = []
        self._size = 0
        self._prev: List[int] = []

    def set_size(self, size: int) -> None:
        if size == self._size:
            return
        self.tree.delete(*self.tree.get_children())
        self._iids = []
        for addr in range(size):
            iid = self.tree.insert("", "end", values=(addr, 0, "0x00000000"))
            self._iids.append(iid)
        self._size = size
        self._prev = [0] * size

    def update_memory(self, ram: List[int]) -> None:
        if len(ram) != self._size:
            self.set_size(len(ram))
        for addr, val in enumerate(ram):
            tags = []
            if val != 0:
                tags.append("nonzero")
            if addr < len(self._prev) and val != self._prev[addr]:
                tags.append("changed")
            self.tree.item(self._iids[addr],
                           values=(addr, val, f"0x{(val & 0xFFFFFFFF):08X}"),
                           tags=tuple(tags))
        self._prev = list(ram)

    def clear_changed(self) -> None:
        self._prev = list(self._prev)

    def _goto_address(self) -> None:
        s = self.search_var.get().strip()
        try:
            addr = int(s, 0)
        except ValueError:
            return
        if 0 <= addr < len(self._iids):
            iid = self._iids[addr]
            self.tree.see(iid)
            self.tree.selection_set(iid)
