# Build e teste nativo ARM64 — Harvest Moon: A Wonderful Life

O workflow compila o launcher SDL2/GLES e as ferramentas `gcdiscover`, `gcbe` e `gc-headless-gcbe` para Linux AArch64. O pacote é construído em Ubuntu 22.04 ARM64 (glibc 2.35) para manter uma baseline compatível com sistemas mais antigos, incluindo Arch R.

## Artefato e instalação

Baixe o artefato `hmawl-r36s-archr-portmaster` na execução mais recente do workflow. O pacote inclui um script de entrada, metadados e a pasta `hmawl/` com os quatro executáveis, scripts e configuração.

Copie para a pasta Ports na partição ROMs:
- `Harvest Moon A Wonderful Life.sh` para `/storage/roms/ports/`
- `hmawl/` para `/storage/roms/ports/hmawl/`

O ambiente PortMaster pode expor essa localização também como `/roms/ports/`.

## Pré-tradução local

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

Guarde `gcdiscover.log`, `gcbe.log` e `headless.log`. O modo headless decodifica o fluxo GX sem desenhar vídeo e sem saída de áudio; serve para identificar o primeiro bloqueio de inicialização.

## Launcher gráfico

Depois da triagem headless, tente:

```sh
bash run-hmawl.sh ./HarvestMoon.rvz
```

O launcher usa o cache `SHADER_CACHE/GYWEE9.gcbe`, `symbols.txt` e `game-config/game.cfg`. No Arch R o script de entrada carrega PortMaster control/mod scripts, o mapeamento de controles, Wayland, PulseAudio/PipeWire e o helper de fullscreen do sway.

## Diagnóstico do Arch R

Execute `bash scripts/check-archr.sh` dentro da pasta `hmawl/`. O resultado `archr-diagnostic.txt` registra arquitetura, glibc, GPU, display, áudio, bibliotecas e dependências ELF sem incluir dados do jogo.

## O que falta comprovar

- Pré-tradução do DOL GYWEE9 real.
- Boot no runtime com a imagem RVZ real.
- OSLink/OSUnlink e tradução dinâmica de wlp0, wlp1 e wlp2.
- Microcódigo DSP/áudio deste título.
- GX, EFB/XFB, apresentação no driver e resolução 640×480.
- Controles, memory card, estabilidade e desempenho no R36S.

O workflow já confirma que as ferramentas compilam, que gcdiscover encontra a função do DOL sintético e que gcbe produz um blob GCBE válido. Esse teste não declara que o DOL real ou o jogo completo já estejam funcionais.
