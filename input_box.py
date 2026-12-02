"""Caixa de diálogo simples para entrada inteira (instrução READ/IN)."""

from __future__ import annotations

import tkinter as tk
from tkinter import simpledialog
from typing import Optional


def ask_int(parent, title: str, prompt: str) -> Optional[int]:
    """Retorna int ou None se cancelado / inválido."""
    return simpledialog.askinteger(title, prompt, parent=parent)


__all__ = ["ask_int"]
