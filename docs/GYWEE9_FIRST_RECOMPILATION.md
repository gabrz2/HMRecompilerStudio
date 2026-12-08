# Primeira recompilação real do DOL GYWEE9

**Resultado: GCBE AArch64 gerado e validado.** A execução foi feita localmente sobre o `main.dol` enviado pelo usuário, usando `gcdiscover` e `gcbe` x86-64 do build host. O DOL, o blob gerado e os módulos não foram enviados ao GitHub.

## Identidade do DOL

- Tamanho: 3.060.224 bytes
- SHA-1: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`
- Game ID: GYWEE9 (GameCube US)

## Descoberta de funções

```text
functions 12087
15 rounds
jump tables 243
unresolved jumps 2
rejected 4
demoted 48
```

Distribuição:
- entry: 3
- call: 5.956
- tail: 436
- pointer: 72
- code_ref: 139
- gap: 5.481

Os dois saltos indiretos não resolvidos são um aviso de cobertura estática. Eles não impediram a tradução; o resultado de recompilação não reportou instruções inválidas.

## Tradução AArch64

```text
functions 12157
instructions 582916
code 20203760 bytes
spilled values 5148
invalid 0
spin loops 66
3.70 s
peak RSS 81476 KB
```

A tradução foi concluída até 100%. O contador `invalid 0` significa que o backend não encontrou instruções PPC inválidas durante esta execução; não significa que todos os comportamentos do jogo tenham sido testados em runtime.

## Blob gerado

- Caminho: `SHADER_CACHE/GYWEE9.gcbe`
- Tamanho: 20.637.936 bytes
- GCBE version: 1
- flags: 0
- translator ID: 32
- funções: 12.157
- imports: 42
- relocations no blob: 29.650
- SHA-1 do DOL dentro do blob: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`
- SHA-256: `6b73fc7130d8692fd3d3b3cc346b76e30d2e1694b6bba4ebc91a3163631bd049`

Também foram verificados a assinatura, os offsets e tamanhos de tabelas, os 42 nomes de import, o ordenamento/intervalos das 12.157 funções e as 29.650 relocations contra a região de código.

## Como transferir para o R36S

O arquivo `HMAWL-GYWEE9-Pretranslated-v1.zip` contém:
- `symbols.txt`
- `SHADER_CACHE/GYWEE9.gcbe`
- `gcdiscover.log`
- `gcbe.log`
- `PRETRADUCAO-GYWEE9.txt`
- `SHA256SUMS.txt`

Extraia o conteúdo diretamente dentro de `/storage/roms/ports/hmawl/`, preservando a pasta `SHADER_CACHE`. Mantenha a imagem original em `hmawl/HarvestMoon.rvz`. Com `symbols.txt` e o cache presentes, o launcher não exige o `main.dol` separado no console.

## Primeira triagem de runtime em QEMU AArch64

O cache real foi carregado pelo runtime headless com o RVZ GYWEE9. O teste curto concluiu 10 segundos de tempo do jogo; o teste prolongado chegou a 34,1 segundos de jogo, com 2.018 fields, framebuffer 640×448 e 1.290 draws GX antes do limite externo do QEMU. O runtime carregou dinamicamente `wlp1.rel` (módulo 2) e recompilou 1.355 funções. O microcódigo DSP carregado foi `64bc6168`, identificado como early AX, cujo modelo existe na Starlet; a rotina inicial `d3d8d1ad` não é modelada e usa o handshake de boot ROM como fallback. Uma captura WAV parcial de 33,38 s gerou samples não nulos a partir de 24,5 s, comprovando atividade do caminho AX/AI em parte do boot. A qualidade auditiva e sincronização ainda não foram validadas. Não houve mensagem fatal antes da interrupção do teste.

Isso comprova início real do runtime e atividade GX/REL, mas não confirma menu/tela de título, vídeo apresentado, todos os módulos REL, áudio audível, controles ou jogabilidade. O teste prolongado foi interrompido pelo limite externo de execução e não terminou naturalmente. Consulte [HEADLESS_QEMU_GYWEE9.md](HEADLESS_QEMU_GYWEE9.md).

## Limite do resultado

Este marco comprova a tradução do DOL real para um blob de código AArch64. Ainda não comprova inicialização do jogo. O próximo teste é executar `gc-headless-gcbe` com o RVZ no Linux ARM64/Arch R e analisar boot, OSLink/REL, DSP/áudio e GX. Depois, testar apresentação gráfica e controles no R36S.
