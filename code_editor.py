"""Editor de código com numeração de linhas e destaque da linha atual.

Suporta comentários (';'), rótulos ('nome:') pois são tratados pelo assembler;
o widget em si é um editor de texto livre. A linha atual em execução é
realçada por `set_current_line`.
"""

from __future__ import annotations

import tkinter as tk
from typing import Optional


class CodeEditor(tk.Frame):
    CURRENT_LINE_TAG = "current_line"

    def __init__(self, master, font=("Consolas", 11), gutter_width: int = 52, **kwargs):
        super().__init__(master, **kwargs)
        self.gutter_width = gutter_width
        self._font = font

        self.gutter = tk.Canvas(
            self, width=gutter_width, background="#F0F0F0",
            highlightthickness=0, bd=0,
        )
        self.gutter.pack(side="left", fill="y")

        self.text = tk.Text(
            self, wrap="none", undo=True, font=font,
            bd=0, padx=6, pady=4, insertwidth=2,
            highlightthickness=1, highlightbackground="#CCCCCC",
        )
        self.text.pack(side="left", fill="both", expand=True)

        self.scroll = tk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.scroll.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=self._on_scroll)

        # tag da linha atual
        self.text.tag_configure(self.CURRENT_LINE_TAG, background="#FFF3C4")
        self.text.tag_raise(self.CURRENT_LINE_TAG)

        # eventos que exigem redesenhar numeração
        for ev in ("<KeyRelease>", "<ButtonRelease-1>", "<MouseWheel>",
                   "<Button-4>", "<Button-5>", "<Configure>", "<KeyPress>"):
            self.text.bind(ev, lambda e: self._redraw_gutter())
        self.text.bind("<<Modified>>", self._on_modified)
        self.text.bind("<KeyPress>", lambda e: self._clear_current_line(), add="+")

        self.gutter.bind("<Configure>", lambda e: self._redraw_gutter())
        self.after_idle(self._redraw_gutter)

    # ------------------------------------------------------------------
    # Texto
    # ------------------------------------------------------------------
    def get_text(self) -> str:
        return self.text.get("1.0", "end-1c")

    def set_text(self, value: str) -> None:
        self.text.delete("1.0", "end")
        self.text.insert("1.0", value)
        self.text.edit_modified(False)
        self._clear_current_line()
        self._redraw_gutter()

    # ------------------------------------------------------------------
    # Linha atual
    # ------------------------------------------------------------------
    def set_current_line(self, line: Optional[int]) -> None:
        """Realça a linha `line` (1-based). None limpa o destaque."""
        self.text.tag_remove(self.CURRENT_LINE_TAG, "1.0", "end")
        if line is None or line < 1:
            return
        total = self.line_count()
        if line > total:
            return
        self.text.tag_add(self.CURRENT_LINE_TAG, f"{line}.0", f"{line}.end+1c")
        # garante que a linha está visível
        self.text.see(f"{line}.0")

    def _clear_current_line(self) -> None:
        self.text.tag_remove(self.CURRENT_LINE_TAG, "1.0", "end")

    def line_count(self) -> int:
        idx = self.text.index("end-1c")
        try:
            return int(idx.split(".")[0])
        except ValueError:
            return 1

    # ------------------------------------------------------------------
    # Numeração de linhas
    # ------------------------------------------------------------------
    def _on_modified(self, _event) -> None:
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self._redraw_gutter()

    def _on_scroll(self, *args) -> None:
        self.scroll.set(*args)
        self._redraw_gutter()

    def _redraw_gutter(self) -> None:
        self.gutter.delete("all")
        total = self.line_count()
        for n in range(1, total + 1):
            info = self.text.dlineinfo(f"{n}.0")
            if info is None:
                continue  # linha não visível
            y = info[1]
            self.gutter.create_text(
                self.gutter_width - 6, y, anchor="ne",
                text=str(n), fill="#909090", font=self._font,
            )
