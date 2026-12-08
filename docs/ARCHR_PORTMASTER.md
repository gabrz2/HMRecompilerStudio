# Integração Arch R / PortMaster — HMAWL

O port é empacotado no layout atual do PortMaster: um script de lançamento e uma pasta de dados minúscula chamada `hmawl/`. O `port.json` version 4 fica na raiz do pacote; ele declara AArch64, glibc mínima 2.35, port experimental e ausência de arquivos do jogo (`rtr=false`).

## Instalação manual

Copie:
- `Harvest Moon A Wonderful Life.sh` para `/storage/roms/ports/`
- `hmawl/` para `/storage/roms/ports/hmawl/`

Adicione sua imagem original como `hmawl/HarvestMoon.rvz`. Para pré-tradução no R36S, coloque também `hmawl/main.dol`; caso gere o cache em outro Linux AArch64, copie `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe` para a pasta hmawl e dispense o DOL separado no console.

## Inicialização

O script:
1. Localiza PortMaster e carrega `control.txt`.
2. Carrega `mod_ArchR.txt` se existir.
3. Executa `get_controls` e exporta `SDL_GAMECONTROLLERCONFIG`.
4. Define SDL para Wayland e PulseAudio (compatibilidade PipeWire) e app ID `hmawl_port`.
5. Inicia o processo de tecla de saída PortMaster.
6. Chama `pm_platform_helper` para fullscreen no sway.
7. Inicia `hmawl_port` com a imagem RVZ, pasta SAVES e SHADER_CACHE.
8. Executa `pm_finish` ao sair.

O frontend usa SDL2 e OpenGL ES 3.1, não OpenGL desktop nem Vulkan.

## Diagnóstico

Na pasta `hmawl/`:

```sh
bash scripts/check-archr.sh
ldd ./hmawl_port
```

Envie `archr-diagnostic.txt`, `gcdiscover.log`, `gcbe.log` e `headless.log` quando existirem. Não copie bibliotecas EGL/GLES/GBM do runner para o port; o runtime deve utilizar as bibliotecas do driver que já estão instaladas no Arch R.

## Licenças e arquivos de jogo

A compilação inclui licenças upstream de gc-recomp (GPL-3.0), Starlet (GPL-3.0) e sbc-port-overlay (MIT), quando ligada. O pacote não contém ISO/RVZ, DOL, REL, saves ou assets proprietários.

**Limite atual:** o launcher, gcdiscover, gcbe e headless runner compilam e passam no smoke test sintético; o DOL GYWEE9 real e o jogo ainda não foram executados no R36S.
