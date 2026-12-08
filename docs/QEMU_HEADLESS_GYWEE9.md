# QEMU headless boot — GYWEE9 / primeira execução real

**Data:** 8 de dezembro de 2026  
**Imagem:** GameCube US GYWEE9 fornecida pelo usuário (RVZ)  
**Runtime:** `gc-headless-gcbe` AArch64 executado em QEMU user-mode com sysroot ARM64 glibc 2.35  
**Blob:** GCBE real gerado a partir do `main.dol` GYWEE9, SHA-256 `6b73fc7130d8692fd3d3b3cc346b76e30d2e1694b6bba4ebc91a3163631bd049`.

## Resultado de 30 segundos

O processo saiu normalmente (exit 0) após 30 segundos de tempo de jogo:

- Runtime aceitou e carregou o blob GCBE.
- Banner: `gcrt: booting GYWEE9, entry 80003154, 12157 functions`.
- XFB observado: 640×448, stride 1280.
- 1.704 campos/retraces em aproximadamente 30 segundos.
- 1.124 draws contabilizados ao final.
- Quatro fibers/threads observadas.
- Fluxo GX decodificado continuamente; o contador de bytes GX alcançou 19.274.048.
- Nenhum erro fatal de instrução/recompilação foi emitido no log.
- Processo terminou com `headless: done after 30.0 s`.

## Módulos REL em runtime

Na primeira execução limpa, o runtime detectou e traduziu dinamicamente:

```text
gcbe: module 2 at 8035cfa0: translated 1355 functions in 1.43 s
```

Pela auditoria dos cabeçalhos REL, o módulo ID 2 corresponde a `wlp1.rel`. O runtime gerou cache `GYWEE9.gcbe.modules/module-2-7b56bf1efc7ff897.gcbe` com 2.333.104 bytes. Isso confirma que o caminho de OSLink/tradução dinâmica foi acionado para esse módulo; os módulos 1 e 3 ainda não foram observados neste teste.

## DSP e áudio

O log informa:

```text
DSP: init code d3d8d1ad not modelled; the boot ROM greets instead
DSP: microcode 64bc6168 (6624 bytes at 002e3da0, entry 0010): early AX
```

O runtime gravou o fluxo de áudio de saída como WAV PCM estéreo, 16-bit, 32 kHz:
- 931.680 frames no arquivo WAV (aproximadamente 29,1 s).
- Os primeiros aproximadamente 20 s permaneceram silenciosos.
- O último trecho contém amostras não-zero (RMS global de aproximadamente 883 em escala PCM int16).

A existência de amostras não-zero mostra que a interface de áudio AI está alimentando o WAV depois que o microcódigo early AX foi carregado. Não demonstra, por si só, que música e efeitos estejam reproduzidos fielmente. A sequência de boot DSP não usa a rotina de init reconhecida pelo hash padrão: ela cai no greeting do boot ROM e prossegue. Isso não impediu o jogo de inicializar o modelo early AX, mas a fidelidade ainda precisa de comparação com o LLE/Dolphin e teste auditivo no dispositivo.

## Observações sobre execução

- `GCRT_VIRTUAL_TIME=1` não foi usado no teste final. A inicialização do título precisa de avanço temporal real para chegar aos retraces. O script `scripts/run-hmawl-headless.sh` foi ajustado para usar o temporizador de tempo real.
- O teste executou em QEMU AArch64 user-mode em um host x86-64. Ele exercita o binário ARM64 e o runtime, mas não mede desempenho real do RK3326, nem testa EGL/GLES/Wayland do Arch R.
- O headless decodifica o fluxo GX, mas não desenha a imagem na tela.
- A imagem RVZ, o DOL e os RELs permaneceram fora do GitHub.

## Próximas tarefas

1. Testar o launcher SDL2/GLES no R36S real e confirmar apresentação de vídeo.
2. Examinar chamadas de áudio e implementar/modelar o código DSP `d3d8d1ad` ou integrar uma alternativa compatível de DSP LLE.
3. Avançar a simulação com entrada de controle e observar quando `wlp0.rel` e `wlp2.rel` são ligados.
4. Testar saves, memory card, estabilidade e desempenho do jogo no dispositivo.

**Conclusão:** o DOL real foi recompilado para AArch64, o blob passou na validação estrutural e o runtime AArch64 executou o jogo por 30 segundos sob QEMU, com GX e um módulo REL ativos. Isso é um primeiro boot headless, não uma versão jogável confirmada nem validação final no R36S físico.
