"""Exemplos prontos carregáveis com um clique."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class Example:
    name: str
    source: str


CONTAGEM = """\
; ============================================
; Contagem / Loop: contar de 1 a 10 e imprimir
; ============================================
    MOV R0, 1          ; R0 = contador inicial
loop:
    PRINT R0           ; imprime R0
    INC R0             ; R0 = R0 + 1
    CMP R0, 11         ; compara R0 com 11
    JL loop            ; enquanto R0 < 11, repete
    HALT
"""

FATORIAL = """\
; ==================================================
; Fatorial: calcula N! armazena na memória e imprime
; resultado em R1 e em RAM[0]
; ==================================================
    MOV R0, 7          ; N
    MOV R1, 1          ; acumulador = 1
loop:
    CMP R0, 1          ; R0 <= 1 ?
    JL done            ; termina quando R0 < 1
    MUL R1, R0         ; acumulador = acumulador * R0
    DEC R0             ; R0 = R0 - 1
    JMP loop
done:
    STORE [0], R1      ; guarda resultado na RAM[0]
    PRINT R1           ; imprime do registrador
    PRINT [0]          ; imprime da memória
    HALT
"""

FIBONACCI = """\
; ==================================================
; Fibonacci: imprime os N primeiros termos
; a=R0, b=R1, i=R2, N=R3, temp=R? (usa pilha/mem)
; ==================================================
    MOV R3, 12         ; quantidade de termos
    MOV R0, 0          ; a = 0
    MOV R1, 1          ; b = 1
    MOV R2, 0          ; i = 0
loop:
    CMP R2, R3
    JG done            ; se i > N, termina
    PRINT R0           ; imprime a
    ; proximo termo: (a, b) = (b, a + b)
    PUSH R1            ; guarda b
    ADD R1, R0         ; b = b + a
    POP R0             ; a = antigo b  (POP usa pilha)
    INC R2             ; i++
    JMP loop
done:
    HALT
"""

SUBROTINAS = """\
; ==================================================
; Sub-rotinas + Condicionais
; max(R0, R1) -> R0 ; demonstra CMP, JG e CALL/RET
; ==================================================
    MOV R0, 23
    MOV R1, 45
    CALL max           ; chama sub-rotina (empilha retorno)
    PRINT R0           ; imprime o maior valor
    HALT

max:                   ; sub-rotina: resultado em R0
    CMP R0, R1         ; compara R0 - R1
    JG max_done        ; se R0 > R1, mantém R0
    MOV R0, R1         ; senão R0 = R1
max_done:
    RET                ; retorna (desempilha endereço)
"""

PILHA = """\
; ==================================================
; Pilha: PUSH/POP e ordem LIFO
; ==================================================
    MOV R0, 111
    MOV R1, 222
    MOV R2, 333
    PUSH R0
    PUSH R1
    PUSH R2
    POP R3             ; R3 = 333 (último a entrar)
    PRINT R3
    POP R3             ; R3 = 222
    PRINT R3
    POP R3             ; R3 = 111
    PRINT R3
    HALT
"""


EXAMPLES: List[Example] = [
    Example("Contagem 1..10 (loop)", CONTAGEM),
    Example("Fatorial N! + memória", FATORIAL),
    Example("Fibonacci + pilha", FIBONACCI),
    Example("Sub-rotinas + condicionais (CALL/RET)", SUBROTINAS),
    Example("Pilha LIFO (PUSH/POP)", PILHA),
]
