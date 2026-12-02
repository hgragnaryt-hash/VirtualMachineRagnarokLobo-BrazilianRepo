# Máquina Virtual (VM) — App Desktop Nativo para Windows

Aplicação **desktop nativa para Windows** (Python 3 + **Tkinter** da biblioteca padrão),
empacotável em um **único arquivo `VmApp.exe` standalone** com **PyInstaller**.
**Sem dependências externas de runtime** (não depende de navegador, servidor web,
nem de instalar Python/PyInstaller no PC final).

Você escreve/edita/salva/carrega programas em uma **linguagem assembly simplificada**,
**monta** (assembler com validação de sintaxe e linha de erro), executa **passo a passo
(Step)**, **continuamente (Run)**, **pausa (Pause)**, **para (Parar)** ou **reinicia (Reset)**,
com controle de **velocidade** (delay em ms), **limite de ciclos**, **tamanho de RAM**, e
**inspetor em tempo real**: Registradores (`R0..R3`, `PC`, `SP`), **Flags** (`ZERO`, `CARRY`,
`NEG`), **Pilha**, **memória RAM** e **console de saída** (`PRINT`), além de **entrada** (`READ`).

---

## 1. Estrutura do projeto (organizado por responsabilidade)

```
VmApp/
  main.py                 # ponto de entrada (Tkinter)
  vm/                     # NÚCLEO DA VM — independente da interface gráfica
    __init__.py
    opcodes.py            # ISA (enum Opcode)
    operands.py           # Operando (REGISTER/IMMEDIATE/MEMORY/LABEL)
    instruction.py        # Instrução montada
    errors.py             # VmErrorCode, VmError, VmException, AssemblyError/Result
    assembler.py          # Montador 2-passos, comentários ';', rótulos, validação
    machine.py            # VirtualMachine: Fetch-Decode-Execute, memória, pilha, flags, sandbox
    snapshot.py           # Foto imutável do estado para a UI
  ui/                     # INTERFACE TKINTER
    __init__.py
    main_app.py           # janela principal, toolbar, painéis, agendamento (Run/Pause/...)
    code_editor.py        # editor com numeração de linhas + destaque da linha atual
    console.py            # console de saída / logs / erros
    registers_view.py     # registradores + flags + estado + ciclos
    ram_view.py           # grade da memória RAM
    stack_view.py         # pilha
    input_box.py          # diálogo de entrada para READ/IN
  examples/
    __init__.py
    examples.py           # exemplos embutidos
  tests/
    test_core.py          # testes do núcleo (não exigem Tkinter)
  requirements.txt
  build.ps1 / build.bat   # scripts de empacotamento
  README.md
```

A **VM não tem acesso a sistema de arquivos, rede ou processos**. O único I/O é
`PRINT` (evento `on_output` para o console) e `READ` (callback `input_provider`),
e o código executado fica **totalmente isolado (sandbox)**.

---

## 2. Arquitetura da Máquina Virtual

### Memória
- **Memória de dados linear (RAM):** array de inteiros 32-bit de **tamanho configurável**
  (padrão 256; 16..65536 na UI). Endereçamento **explícito** `[addr]`.
  **Proteção de limites:** acesso `addr < 0` ou `addr >= tamanho` → `INVALID_MEMORY_ACCESS`
  (**SEGFAULT** / out-of-bounds). A RAM é restaurada no `Reset`.
- **Memória de programa:** lista de instruções montadas, **separada** da RAM (Harvard).
  `PC` (Program Counter) é o índice da próxima instrução. `PC` fora dos limites →
  `PC_OUT_OF_RANGE`. Recomenda-se terminar com `HALT`.

### Registradores
- **Uso geral:** `R0`, `R1`, `R2`, `R3` (inteiros **32-bit com sinal**, wrap-around).
- **Especiais:** `PC` (Program Counter), `SP` (Stack Pointer = nº de itens na pilha),
  `FLAGS`.
- **FLAGS:** `ZERO` (resultado == 0), `CARRY`, `NEG` (resultado < 0).

### Pilha (Call / Operand Stack)
- Pilha **unificada** (`PUSH`/`POP` + `CALL`/`RET`), **tamanho configurável** (padrão 256).
- `SP` = nº de itens; vazia `SP=0`. `POP`/`RET` em pilha vazia → `STACK_UNDERFLOW`;
  `PUSH`/`CALL` além da capacidade → `STACK_OVERFLOW`.
- `CALL target` empilha o **endereço de retorno** (PC já avançado) e salta; `RET` desempilha
  e restaura `PC`. Sub-rotinas **aninhadas** funcionam.

### Ciclo Fetch-Decode-Execute
1. **Fetch:** lê instrução em `PC`, avança `PC`.
2. **Decode:** opcode + operandos já resolvidos pelo assembler (rótulos → endereços).
3. **Execute:** atualiza registradores/memória/pilha/flags, dispara I/O ou erro.

---

## 3. Conjunto de instruções (ISA)

Sintaxe: `MNEMONICO op1, op2`. **Mnemônicos insensíveis a maiúsculas/minúsculas.**
Comentários `;`. Rótulos `nome:`. `Rn` = `R0..R3`. Imediato inteiro `123`, `-5`, `+7`,
`0x1A`/`0X1a`, `0b1010`/`0B11`. Memória explícita `[N]` (direto) ou `[Rn]` (indireto).
Aliases: **`JE`=`JZ`, `JNE`=`JNZ`, `OUT`=`PRINT`, `IN`=`READ`.**

| Grupo | Instrução | Operandos | Semântica | Flags |
|---|---|---|---|---|
| Sistema | `NOP` | — | nada | — |
| Dados | `MOV` | `dest_reg, src` | `dest = src` (reg/imm/mem) | — |
| Dados | `LOAD` | `dest_reg, [addr]` | `dest = RAM[addr]` (`[N]`/`[Rn]`) | — |
| Dados | `STORE` | `[addr], src` | `RAM[addr] = src` (reg/imm) | — |
| Pilha | `PUSH` | `src` | empilha | — |
| Pilha | `POP` | `dest_reg` | `dest = desempilha` | — |
| Arit. | `ADD` | `dest_reg, src` | `dest += src` | Z,N,C |
| Arit. | `SUB` | `dest_reg, src` | `dest -= src` | Z,N,C |
| Arit. | `MUL` | `dest_reg, src` | `dest *= src` | Z,N (C=0) |
| Arit. | `DIV` | `dest_reg, src` | `dest /= src` (truncado); **erro se src==0** | Z,N (C=0) |
| Arit. | `INC` | `dest_reg` | `dest++` | Z,N |
| Arit. | `DEC` | `dest_reg` | `dest--` | Z,N |
| Lógica | `AND` | `dest_reg, src` | `dest &= src` | Z,N,C=0 |
| Lógica | `OR` | `dest_reg, src` | `dest \|= src` | Z,N,C=0 |
| Lógica | `XOR` | `dest_reg, src` | `dest ^= src` | Z,N,C=0 |
| Lógica | `NOT` | `dest_reg` | `dest = ~dest` | Z,N,C=0 |
| Lógica | `CMP` | `a, b` | compara `a-b` **sem gravar** | Z,N,C |
| Fluxo | `JMP` | `target` | `PC = target` | — |
| Fluxo | `JZ`/`JE` | `target` | salta se `ZERO` | — |
| Fluxo | `JNZ`/`JNE` | `target` | salta se `!ZERO` | — |
| Fluxo | `JG` | `target` | salta se `!ZERO && !NEG` | — |
| Fluxo | `JL` | `target` | salta se `NEG` | — |
| Fluxo | `CALL` | `target` | empilha retorno; `PC=target` | — |
| Fluxo | `RET` | — | `PC = desempilha` | — |
| Fluxo | `HALT` | — | para a execução | — |
| I/O | `PRINT`/`OUT` | `src` | imprime `src` no console | — |
| I/O | `READ`/`IN` | `dest_reg` | lê inteiro (fila/diálogo) | — |

`target` = rótulo ou endereço numérico.

### Semântica das flags
- `ZERO`: resultado == 0. `NEG`: resultado < 0.
- `CARRY`: **ADD** → carry-out unsigned (32-bit); **SUB**/**CMP** → *borrow*; operações
  lógicas e `MUL`/`DIV` → 0; `INC`/`DEC` não alteram; `JG`/`JL` usam `ZERO`+`NEG`
  (comparação com sinal).
- `CMP a, b`: calcula `a - b` só para ajustar flags. Ex.: `CMP R0, R1; JG label`.
- Aritmética em **32-bit com wrap-around**. `DIV` trunca em direção a zero; divisão por
  zero → `DIVISION_BY_ZERO`.

---

## 4. Tratamento de erros e sandbox

Mensagens claras no console + `VmState.ERROR`. Códigos (`VmErrorCode`):
`INVALID_INSTRUCTION` (instrução inválida), `UNKNOWN_LABEL` (rótulo inexistente),
`INVALID_OPERAND`, `DIVISION_BY_ZERO`, `INVALID_MEMORY_ACCESS` (**SEGFAULT**),
`STACK_OVERFLOW`, `STACK_UNDERFLOW`, `PC_OUT_OF_RANGE`, `CYCLE_LIMIT_EXCEEDED`, `INPUT_MISSING`.
(`ARITHMETIC_OVERFLOW` existe reservado; a aritmética usa **wrap 32-bit**, e só divisão
por zero é tratada como erro.) Erros **não derrubam a aplicação**; a VM para.

- **Montagem:** validação de sintaxe com **linha de erro** (`AssemblyError.line`),
  mnemônico desconhecido, nº de operandos, tipo de operando, rótulo inexistente, rótulo duplicado.
- **Loops infinitos:** `max_cycles` configurável por execução; ao exceder →
  `CYCLE_LIMIT_EXCEEDED`. **Parada imediata** (`Parar`/`Pause`, botão + `vm.stop()`).
- **Sandbox:** a VM só tem instruções; nenhuma acessa arquivos, processos, rede ou SO.
  `PRINT`/`READ` são os únicos I/O e são mediados pelo host.

---

## 5. Programas de exemplo embutidos

Carregáveis com um clique (combo **Exemplo**) e em `examples/examples.py`:

1. **Contagem 1..10 (loop)** — `MOV`/`PRINT`/`INC`/`CMP`/`JL`.
2. **Fatorial N! + memória** — `MUL`, `DEC`, `JMP`, `STORE [0]`, `PRINT`, `PRINT [0]`.
3. **Fibonacci + pilha** — `PUSH`/`POP`, `ADD`, `CMP`, `JG`.
4. **Sub-rotinas + condicionais (CALL/RET)** — `CALL`, `CMP`, `JG`, `RET`, `max(R0,R1)`.
5. **Pilha LIFO (PUSH/POP)**.

Formato de arquivo: **`.vm`** ou **`.asm`** (texto UTF-8), abrir/salvar na toolbar.

---

## 6. Rodar em desenvolvimento

```powershell
cd VmApp
py main.py
```

Requisitos: **Python 3** com **Tkinter** (incluso). Nenhuma lib externa.
**Construir/reinstalar PyInstaller** só é necessário para gerar o `.exe`.

Rodar testes do núcleo:
```powershell
py -m unittest discover -s tests -v
```

---

## 7. Empacotar em UM ÚNICO `.EXE` STANDALONE (Windows)

Pré-requisito (máquina de build): `pip install pyinstaller` (ou `py -m pip install pyinstaller`).

### Comando exato de terminal
```powershell
cd VmApp
py -m PyInstaller --onefile --windowed --name VmApp --clean --noconfirm main.py
```
Saída: **`dist\VmApp.exe`** — um único arquivo, **não** precisa de Python nem de nada
instalado no PC final. Roda com duplo-clique. (Equivalente em `cmd`: `python -m PyInstaller ...`.)

### Atalhos
```powershell
.\build.ps1      # PowerShell
```
```cmd
build.bat        :: cmd
```

### Detalhes úteis
- `--onefile`: tudo (Python + Tcl/Tk + pacotes `vm`/`ui`/`examples`) num só `.exe`.
- `--windowed`: sem console preto; **não remover** `main.py` nem renomear `main()`.
- `--name VmApp`: nome do executável. `--clean`: limpa cache. `--noconfirm`: sobrescreve.
- Recursos extra (ex.: `assets/app.ico`): acrescentar `--icon assets\app.ico`
  e `--add-data "assets;assets"`.
- **Não** é preciso `--hidden-import`: `vm`, `ui`, `examples` são pacotes locais
  importados estaticamente. `main.py` também insere a pasta no `sys.path` e usa
  `sys._MEIPASS` para recursos dentro do bundle.

> Build nativo **Windows** (o `.exe` é para Windows; rode o comando num Windows com
> Python + PyInstaller). O núcleo `vm/` é portátil e também roda headless.

---

## 8. Controles da interface

**Toolbar:** `Montar`, `▶ Run`, `⏭ Step`, `⏸ Pause`, `⏹ Parar`, `↺ Reset`,
`Abrir`, `Salvar`, `Exemplo`, **Velocidade** (delay ms, slider 0–1000),
**RAM** (tamanho), **Max ciclos**.
**Editor:** numeração de linhas, `;` comentários, `nome:` rótulos, **destaque da linha atual**.
**Inspetor:** Registradores, Flags, Pilha (com `SP`/topo), **RAM** (end/dec/hex, realçe alterado,
ir-para-endereço), estado + ciclos. **Console:** `PRINT`, logs, erros, `Limpar`.
**Entrada:** `READ`/`IN` usa fila + diálogo de inteiro.

**Execução cooperativa (single-thread Tkinter):** `Run` agenda `vm.step()` via `root.after(delay)`.
`Pause` cancela agendamento e pausa; `Parar` parada imediata; `Step` executa exatamente 1 instrução;
`Reset` restaura PC/registradores/flags/pilha/RAM/ciclos. `Run` em `HALTED`/`ERROR` não reinicia.

---

## Licença / Uso

Código-fonte completo fornecido sem omissões. Uso educacional/aplicações próprias.
