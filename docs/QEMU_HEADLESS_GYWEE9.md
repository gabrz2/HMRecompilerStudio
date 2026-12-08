# QEMU headless boot — GYWEE9 / build 49

**Data:** 8 de dezembro de 2026  
**Entrada:** imagem RVZ GameCube US GYWEE9 fornecida pelo usuário  
**Runtime:** binário `gc-headless-gcbe` do pacote PortMaster build 49, AArch64 em QEMU user-mode com sysroot ARM64 glibc 2.35  
**GCBE:** SHA-256 `6b73fc7130d8692fd3d3b3cc346b76e30d2e1694b6bba4ebc91a3163631bd049`.

## Resultado

O processo terminou normalmente com exit code 0, após 30 segundos de tempo de jogo:

- Banner: `gcrt: booting GYWEE9, entry 80003154, 12157 functions`.
- XFB: 640×448, stride 1280.
- Em 29,2 s: 1.643 campos/retraces, 1.092 draws e 12.848.160 bytes de fluxo GX contabilizados.
- Quatro fibers/threads observadas.
- Nenhum erro fatal de instrução ou carregamento do blob.
- Final: `headless: done after 30.0 s`.

## Tradução dinâmica de REL

Na execução limpa, o runtime registrou:

```text
gcbe: module 2 at 8035cfa0: translated 1355 functions in 1.47 s
```

O módulo ID 2 corresponde a `wlp1.rel`. Foi criado o cache dinâmico `GYWEE9.gcbe.modules/module-2-7b56bf1efc7ff897.gcbe` (2.333.104 bytes). Os módulos IDs 1 e 3 (`wlp0.rel` e `wlp2.rel`) ainda não foram observados durante esta sessão.

## DSP e áudio

Mensagens do runtime:

```text
DSP: init code d3d8d1ad not modelled; the boot ROM greets instead
DSP: microcode 64bc6168 (6624 bytes at 002e3da0, entry 0010): early AX
```

Uma gravação `GCRT_DSP_RECORD` confirmou o greeting de fallback `0x8071FEED`, seguido pelo upload do microcódigo `0x64BC6168`. Esse hash é early AX/MusyX e já possui modelo no Starlet (`src/dsp/ax.cpp`). Portanto, o init code não reconhecido não impediu o jogo de iniciar o modelo early AX.

O WAV de saída foi estéreo PCM 16-bit, 32 kHz, com 893.760 frames (27,93 s armazenados). Os primeiros 20 s ficaram silenciosos e o trecho final teve amostras não-zero. Isso demonstra atividade da saída AI, mas não comprova fidelidade de música/efeitos. O init code `d3d8d1ad` e a saída de áudio ainda precisam de comparação com Dolphin DSP LLE.

## Limites

- QEMU user-mode exercita o binário AArch64, mas não mede o desempenho real do RK3326.
- O headless decodifica GX, mas não renderiza a imagem na tela.
- SDL2/GLES, Wayland, áudio físico, controles, saves e desempenho no R36S permanecem sem validação.
- O teste de 30 s não chegou a demonstrar uma sessão interativa nem carregou ainda `wlp0.rel` e `wlp2.rel`.
- A imagem RVZ, DOL e RELs do usuário ficaram fora do GitHub.

**Conclusão:** primeiro boot headless real de GYWEE9 confirmado sob QEMU com o mesmo executável build 49 incluído no pacote Arch R. Ainda não é uma versão jogável confirmada no R36S.
