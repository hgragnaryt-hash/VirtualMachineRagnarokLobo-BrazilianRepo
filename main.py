"""Ponto de entrada da aplicação VM para Windows (Tkinter).

Execução em desenvolvimento:
    py main.py

Empacotamento em um único .exe standalone:
    py -m PyInstaller --onefile --windowed --name VmApp main.py
(ou execute build.ps1 / build.bat)
"""

from __future__ import annotations

import os
import sys
import tkinter as tk


def _resource_path(relative: str) -> str:
    """Resolve caminho de recursos tanto em dev quanto dentro do .exe PyInstaller."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def main() -> None:
    # garante que pacotes locais sejam encontrados (inclusive no bundle)
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)

    from ui import MainApp

    root = tk.Tk()
    try:
        # ícone opcional se existir
        ico = _resource_path(os.path.join("assets", "app.ico"))
        if os.path.exists(ico):
            root.iconbitmap(ico)
    except Exception:
        pass

    app = MainApp(root)
    app.run()


if __name__ == "__main__":
    main()
