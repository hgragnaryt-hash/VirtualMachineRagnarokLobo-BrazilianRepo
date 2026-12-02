"""Área de console de saída (stdout da VM + logs + erros)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk


class Console(tk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)

        header = ttk.Frame(self)
        header.pack(side="top", fill="x")
        ttk.Label(header, text="Console de saída", font=("Segoe UI", 9, "bold")).pack(side="left", padx=4, pady=2)
        ttk.Button(header, text="Limpar", command=self.clear, width=8).pack(side="right", padx=4, pady=2)

        body = ttk.Frame(self)
        body.pack(side="top", fill="both", expand=True)

        self.text = tk.Text(body, height=10, wrap="word", font=("Consolas", 10),
                            bd=0, padx=6, pady=4, state="disabled",
                            highlightthickness=1, highlightbackground="#CCCCCC")
        self.text.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.text.yview)
        sb.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=sb.set)

        self.text.tag_configure("error", foreground="#C62828")
        self.text.tag_configure("ok", foreground="#2E7D32")
        self.text.tag_configure("info", foreground="#1565C0")
        self.text.tag_configure("output", foreground="#000000")

    # ------------------------------------------------------------------
    def _append(self, message: str, tag: str = "output") -> None:
        self.text.configure(state="normal")
        self.text.insert("end", message + "\n", tag)
        self.text.see("end")
        self.text.configure(state="disabled")

    def log(self, message: str) -> None:
        self._append(message, "output")

    def log_output(self, message: str) -> None:
        self._append(message, "output")

    def log_info(self, message: str) -> None:
        self._append(message, "info")

    def log_ok(self, message: str) -> None:
        self._append(message, "ok")

    def log_error(self, message: str) -> None:
        self._append("ERRO: " + message, "error")

    def clear(self) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")
