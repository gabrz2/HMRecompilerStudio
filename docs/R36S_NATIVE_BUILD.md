# Build e teste nativo ARM64 — Harvest Moon: A Wonderful Life

O workflow compila o launcher SDL2/GLES e as ferramentas `gcdiscover`, `gcbe` e `gc-headless-gcbe` para Linux AArch64. O pacote é construído em Ubuntu 22.04 ARM64 (glibc 2.35) para manter uma baseline compatível com sistemas mais antigos, incluindo Arch R.

## Artefato e instalação

Baixe o artefato `hmawl-r36s-archr-portmaster` na execução mais recente do workflow. O pacote inclui um script de entrada, metadados e a pasta `hmawl/` com os quatro executáveis, scripts e configuração.

Copie para a pasta Ports na partição ROMs:
- `Harvest Moon A Wonderful Life.sh` para `/storage/roms/ports/`
- `hmawl/` para `/storage/roms/ports/hmawl/`

O ambiente PortMaster pode expor essa localização também como `/roms/ports/`.

## Cache pré-traduzido do DOL GYWEE9\n\nO DOL GYWEE9 enviado pelo usuário já foi traduzido em host Linux x86-64. O blob GCBE gerado é AArch64 e foi validado estruturalmente; ele não foi executado ainda pelo runtime. O pacote de cache contém `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe` e pode ser extraído diretamente na raiz de `hmawl/`. Com esses dois arquivos presentes, o launcher não exige `main.dol` separado no R36S. Consulte [o relatório da tradução real](GYWEE9_REAL_TRANSLATION.md).\n\n## Pré-tradução local

Coloque o DOL exportado pelo HM Recompiler Studio em `hmawl/main.dol` e a imagem original em `hmawl/HarvestMoon.rvz`. Na pasta `hmawl/`, execute:

```sh
bash scripts/pretranslate-hmawl.sh ./main.dol
```

O script:
1. Confere o SHA-1 do main.dol GYWEE9: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`.
2. Executa gcdiscover e gera `symbols.txt`.
3. Executa gcbe com o mesmo mapa de símbolos e a configuração do jogo.
4. Gera `SHADER_CACHE/GYWEE9.gcbe`.
5. Executa `validate-gcbe.py` para conferir cabeçalho, versão, flags, hash do DOL e os limites de funções/imports/relocations.

Também é possível executar essas etapas em outro Linux AArch64, inclusive Debian no celular, e copiar somente `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe` para a pasta `hmawl/` no R36S. Com o cache pronto, a cópia separada do main.dol deixa de ser necessária no console.

## Triagem headless

Antes do launcher gráfico, execute:

```sh
bash scripts/run-hmawl-headless.sh ./HarvestMoon.rvz 30
```

Guarde `gcdiscover.log`, `gcbe.log` e `headless.log`. Para o cache pré-traduzido, os dois primeiros logs já acompanham o pacote; o log novo mais importante é `headless.log`. O script não força `GCRT_VIRTUAL_TIME`: ele usa o temporizador de tempo real para permitir que o boot chegue aos retraces. O modo headless decodifica o fluxo GX sem desenhar vídeo e sem saída de áudio; serve para identificar o primeiro bloqueio de inicialização.

## Launcher gráfico

Depois da triagem headless, tente:

```sh
bash run-hmawl.sh ./HarvestMoon.rvz
```

O launcher usa o cache `SHADER_CACHE/GYWEE9.gcbe`, `symbols.txt` e `game-config/game.cfg`. No Arch R o script de entrada carrega PortMaster control/mod scripts, o mapeamento de controles, Wayland, PulseAudio/PipeWire e o helper de fullscreen do sway.

## Diagnóstico do Arch R

Execute `bash scripts/check-archr.sh` dentro da pasta `hmawl/`. O resultado `archr-diagnostic.txt` registra arquitetura, glibc, GPU, display, áudio, bibliotecas e dependências ELF sem incluir dados do jogo.

## DOL GYWEE9 pré-traduzido

A primeira tradução do DOL real foi realizada localmente com as ferramentas host x86-64:
- gcdiscover: 12.087 funções descobertas, 243 jump tables e 2 saltos indiretos não resolvidos;
- gcbe: 12.157 funções emitidas, 582.916 instruções processadas, 20.203.760 bytes de código AArch64, 5.148 spills, 66 spin loops e zero instruções inválidas;
- blob GCBE final: 20.637.936 bytes, 42 imports, 29.650 relocations, flags=0, translator=32;
- SHA-256 do blob: `6b73fc7130d8692fd3d3b3cc346b76e30d2e1694b6bba4ebc91a3163631bd049`.

A estrutura e o hash do blob foram validados. O ZIP de cache gerado contém `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe`; extraia diretamente na pasta `hmawl/` do R36S. Relatório detalhado: [GYWEE9_FIRST_RECOMPILATION.md](GYWEE9_FIRST_RECOMPILATION.md).

## Resultado headless inicial com o RVZ GYWEE9 real

O runtime abriu o disco, iniciou em `0x80003154`, executou GX e usou framebuffer 640×448. O REL ID 2 (`wlp1.rel`) foi traduzido dinamicamente com 1.355 funções. O microcódigo DSP foi reconhecido como early AX (`64bc6168`), embora a rotina de inicialização do OS use o fallback de boot ROM. Uma captura WAV parcial registrou samples não nulos a partir de cerca de 24,5 s, mas ainda não houve avaliação auditiva da qualidade. A simulação curta concluiu 10 segundos; o teste prolongado atingiu 34,1 segundos de jogo, 2.018 fields e 1.290 draws antes do limite externo de execução. Não houve fatal error observado, mas também não foi confirmada a tela de título ou o jogo interativo. Relatório: [HEADLESS_QEMU_GYWEE9.md](HEADLESS_QEMU_GYWEE9.md).

## Resultado do primeiro boot headless em QEMU\n\nO DOL GYWEE9 foi carregado no runtime ARM64 via QEMU user-mode por 30 segundos de tempo de jogo. O XFB reportou 640×448, 1.704 campos e 1.124 draws; `wlp1.rel` (module ID 2) foi traduzido dinamicamente com 1.355 funções. O log reporta o código de init DSP `d3d8d1ad` como não modelado e identifica microcódigo `early AX`. O resultado é um primeiro boot headless, não a validação do frontend ou do hardware real. Detalhes em [QEMU_HEADLESS_GYWEE9.md](QEMU_HEADLESS_GYWEE9.md).\n\n## O que falta comprovar

- Pré-tradução do DOL GYWEE9 real.
- Boot no runtime com a imagem RVZ real.
- OSLink/OSUnlink e tradução dinâmica de wlp0, wlp1 e wlp2.
- Microcódigo DSP/áudio deste título.
- GX, EFB/XFB, apresentação no driver e resolução 640×480.
- Controles, memory card, estabilidade e desempenho no R36S.

O workflow já confirma que as ferramentas compilam, que gcdiscover encontra a função do DOL sintético e que gcbe produz um blob GCBE válido. Esse teste não declara que o DOL real ou o jogo completo já estejam funcionais.
