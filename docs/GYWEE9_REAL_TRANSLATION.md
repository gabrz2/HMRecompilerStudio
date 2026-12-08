# Primeira tradução real do DOL GYWEE9 para AArch64

**Data:** 8 de dezembro de 2026  
**Entrada:** `main.dol` enviado pelo usuário, Harvest Moon: A Wonderful Life, GameCube US  
**Ferramentas:** `gcdiscover` + `gcbe` do gc-recomp, revisão upstream `f0478559373feaa08deac2a4a5f117d978b6cf21`  
**Execução:** Linux x86-64 host; o backend emite instruções AArch64. O DOL e o GCBE ficaram fora do GitHub.

## Integridade da entrada

- Tamanho do DOL: 3.060.224 bytes.
- SHA-1: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374` (corresponde ao DOL extraído da RVZ GYWEE9).
- SHA-256: `4f2fea4d578bd4001b4f6646bde55c6fb41956a422cfd72dd556a8c8bcc9b919`.

## Descoberta de funções — gcdiscover

Saída do processo:

```text
functions 12087, 15 rounds, jump tables 243, unresolved jumps 2, rejected 4, demoted 48
entry 3
call 5956
tail 436
pointer 72
code_ref 139
gap 5481
```

A lista `symbols.txt` foi gerada pelo próprio gcdiscover e usada como entrada do gcbe.

### Comparação com functions_cfg.csv anterior

A lista de análise heurística enviada anteriormente tinha 12.717 intervalos com início único. Ao comparar os endereços iniciais:
- 12.064 inícios coincidem com gcdiscover.
- 11.557 coincidências também têm o mesmo endereço final.
- 653 inícios da lista heurística não aparecem como início separado no gcdiscover; 625 desses estão dentro de um intervalo maior descoberto.
- 28 endereços heurísticos ficam fora dos intervalos descobertos.
- gcdiscover registra 23 inícios extras em relação à lista heurística.

Essa comparação mede concordância entre duas análises; `functions_cfg.csv` não é ground truth. Em particular, endereços dentro de uma função maior podem representar labels internas, blocos de controle ou falsos positivos e não devem ser contados automaticamente como funções independentes.

## Tradução real — gcbe

```text
functions 12157
instructions 582916
code 20203760 bytes
spilled values 5148
invalid 0
spin loops 66
time 2.59 s
peak RSS 81676 KB
```

O resultado é uma imagem GCBE com 20.637.936 bytes no total. O backend gerou 20.203.760 bytes de código AArch64. O contador `invalid 0` significa que o tradutor não reportou instruções inválidas durante esta geração; não significa que o jogo já tenha iniciado ou que todas as rotas de execução tenham sido exercitadas.

## Validação do contêiner GCBE

- Magic: `GCBE`.
- Versão: 1.
- Translator ID: 32.
- Flags: 0 (mesma configuração de symbols do launcher).
- DOL SHA-1 gravado no blob: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`.
- Funções: 12.157.
- Imports: 42.
- Relocations: 29.650.
- Código AArch64: 20.203.760 bytes.
- SHA-256 do blob: `6b73fc7130d8692fd3d3b3cc346b76e30d2e1694b6bba4ebc91a3163631bd049`.

O validador conferiu cabeçalho, offsets, tamanho total, SHA-1 do DOL, strings de imports terminadas em NUL, ordenação/intervalos de funções e limites das relocations.

### Auditoria dos imports

Todos os 42 nomes importados têm correspondência no loader do gc-recomp ou nas exportações C do runtime, incluindo `hle_OSSaveContext` e `hle_OSLoadContext` em `runtime/src/os.cpp`. Não foi encontrado import sem implementação correspondente na revisão upstream consultada. A ligação dinâmica precisa ainda ser confirmada no processo executando em AArch64.

## Pontos que permanecem abertos

1. gcdiscover reportou 2 indirect jumps não resolvidos. O arquivo heurístico anterior sinalizava um `bctrl` em `0x80235DA0`; isso é uma pista para o diagnóstico, não prova de que seja o mesmo caso contado pelo gcdiscover.
2. Os módulos REL ainda não foram carregados pelo runtime durante a execução real. A análise estrutural confirmou suas tabelas, mas OSLink/OSUnlink não foi exercitado.
3. O blob ainda não foi carregado pelo runtime AArch64 nem testado com a imagem RVZ.
4. DSP/microcódigo, áudio, GX, apresentação de vídeo, controles, memory card e desempenho no R36S seguem sem validação.

## Próxima verificação

Copiar `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe` para a pasta `hmawl/` do pacote Arch R, colocar a RVZ original como `HarvestMoon.rvz` e executar:

```sh
bash scripts/run-hmawl-headless.sh ./HarvestMoon.rvz 30
```

O arquivo `headless.log` resultante deve mostrar o primeiro bloqueio real de boot, se existir. O DOL, RELs, RVZ e GCBE permanecem fora do repositório público.
