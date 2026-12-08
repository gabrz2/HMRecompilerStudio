# Build e teste nativo ARM64 — Harvest Moon: A Wonderful Life

O workflow compila o launcher SDL2/GLES e as ferramentas `gcdiscover`, `gcbe` e `gc-headless-gcbe` para Linux AArch64. O pacote PortMaster é construído em Ubuntu 22.04 ARM64 (glibc 2.35).

## Instalação no Arch R

Copie os itens do pacote pré-traduzido:

- `Harvest Moon A Wonderful Life.sh` para `/storage/roms/ports/`
- `hmawl/` para `/storage/roms/ports/hmawl/`

Coloque sua imagem GameCube US original em `hmawl/HarvestMoon.rvz`.

O pacote pré-traduzido já inclui:
- `symbols.txt`
- `SHADER_CACHE/GYWEE9.gcbe`
- `game-config/game.cfg`
- `hmawl_port`, `gc-headless-gcbe`, `gcdiscover` e `gcbe`

Não é necessário colocar `main.dol` separado no R36S. O launcher gráfico declara `game.symbols = "symbols.txt"`, compatível com flags 0 do cache pré-traduzido, e valida o hash do DOL extraído do disco antes de carregar o blob.

## Pré-tradução local alternativa

Se estiver usando um pacote de ferramenta sem cache, coloque o DOL em `hmawl/main.dol` e execute:

```sh
bash scripts/pretranslate-hmawl.sh ./main.dol
```

O script verifica o SHA-1 GYWEE9, executa `gcdiscover` e `gcbe`, cria `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe`, e valida o contêiner GCBE.

## Triagem headless

Antes de tentar a interface gráfica:

```sh
bash scripts/run-hmawl-headless.sh ./HarvestMoon.rvz 30
```

O script usa tempo real e **não** força `GCRT_VIRTUAL_TIME=1`, pois este jogo precisa avançar até os retraces durante a inicialização. O resultado fica em `headless.log`.

O runtime headless decodifica GX, mas não renderiza vídeo nem reproduz áudio. É uma ferramenta para obter o primeiro erro de boot/compatibilidade.

## Resultado já obtido

O executável headless do mesmo pacote PortMaster build 49 executou a RVZ real por 30 segundos sob QEMU AArch64 user-mode, com exit code 0, XFB 640×448 e tradução dinâmica de `wlp1.rel` (1.355 funções). O relatório completo está em [QEMU_HEADLESS_GYWEE9.md](QEMU_HEADLESS_GYWEE9.md).

O microcódigo DSP carregado foi early AX (`0x64BC6168`), que possui modelo Starlet. O código de init DSP `0xD3D8D1AD` ainda não é reconhecido pelo HLE e usa o greeting do boot ROM como fallback. O fluxo AI produziu amostras PCM não-zero no trecho final, mas a fidelidade do áudio não foi comparada com Dolphin DSP LLE. Veja [DSP_BRINGUP_GYWEE9.md](DSP_BRINGUP_GYWEE9.md).

## Diagnóstico no R36S

Se o port não abrir, execute na pasta `hmawl/`:

```sh
bash scripts/check-archr.sh
ldd ./hmawl_port
```

Envie `archr-diagnostic.txt`, `headless.log` e, se existirem, `gcdiscover.log` e `gcbe.log`. Não copie bibliotecas EGL/GLES/GBM do runner para o port; use as bibliotecas do driver já instaladas no Arch R.

## O que ainda falta comprovar

- Apresentação gráfica SDL2/GLES/Wayland no R36S real.
- Carregamento de `wlp0.rel` e `wlp2.rel`.
- Fidelidade de DSP/áudio e comportamento do init code.
- Controles, memory card, saves e estabilidade.
- Desempenho e jogabilidade interativa no RK3326.

O teste QEMU é um primeiro boot headless, não uma declaração de que o jogo já seja jogável no aparelho.
