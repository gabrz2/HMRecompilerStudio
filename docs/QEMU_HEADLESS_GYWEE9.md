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


### Módulos REL: lista real em runtime

A build 51 acrescenta `GCRT_MODULE_TRACE=1`, que registra a lista `__OSModuleInfoList` sempre que ela muda, após os callbacks de link/unlink. No boot de 30 s, com RVZ e GCBE reais e temporização DI intermediária (6 MB/s, busca base 10 ms), foram registrados estes estados:

```text
gcbe: module-list changed: 1 linked module(s)
gcbe: module id=2 info=8035cfa0 version=3 prolog=803a2a8c epilog=803a2adc unresolved=803a2b28 sections=6 key=7b56bf1efc7ff897
gcbe: module-list changed: 0 linked module(s)
gcbe: module-list changed: 1 linked module(s)
gcbe: module id=2 info=8035cfa0 version=3 prolog=803a2a8c epilog=803a2adc unresolved=803a2b28 sections=6 key=7b56bf1efc7ff897
```

Portanto, `wlp1.rel` (ID 2) é ligado, removido da lista e ligado novamente no mesmo endereço com o mesmo código. O cache dinâmico é reutilizado; a segunda ligação não exige recompilar as 1.355 funções. Não apareceu nenhum ID 1 (`wlp0.rel`) ou ID 3 (`wlp2.rel`) durante esses 30 s.

A auditoria do stream de imports encontrou três referências REL24 de `wlp1.rel` para a seção executável 1 de `wlp2.rel`, nos addends 120.012, 119.416 e 118.384. No snapshot de RAM, os três branches apontam para `0x803A2B28`, que corresponde ao campo `unresolved` do módulo 2; a primeira instrução nesse endereço é `blr`. Isso é compatível com o comportamento do SDK: quando o módulo importado ainda não está ligado, o chamador pode manter as chamadas no handler unresolved; quando o módulo de destino for ligado, o SDK aplica as relocações também nos módulos já carregados. Assim, a ausência de ID 3 nessa inicialização não prova erro no REL loader, mas ainda precisamos observar uma fase que efetivamente ligue `wlp2`.

A tentativa de estender a execução instrumentada a 40 s foi encerrada pelo limite externo da ferramenta em aproximadamente 34,1 s de tempo do jogo, sem o marcador normal `headless: done`. Até o último registro, o contador GX continuava crescendo; esse resultado é timeout do teste, não evidência de travamento do jogo.


## DSP e áudio

Mensagens do runtime:

```text
DSP: init code d3d8d1ad not modelled; the boot ROM greets instead
DSP: microcode 64bc6168 (6624 bytes at 002e3da0, entry 0010): early AX
```

Uma gravação `GCRT_DSP_RECORD` confirmou o greeting de fallback `0x8071FEED`, seguido pelo upload do microcódigo `0x64BC6168`. Esse hash é early AX/MusyX e já possui modelo no Starlet (`src/dsp/ax.cpp`). Portanto, o init code não reconhecido não impediu o jogo de iniciar o modelo early AX.

O WAV de saída foi estéreo PCM 16-bit, 32 kHz, com 893.760 frames (27,93 s armazenados). Os primeiros 20 s ficaram silenciosos e o trecho final teve amostras não-zero. Isso demonstra atividade da saída AI, mas não comprova fidelidade de música/efeitos. O init code `d3d8d1ad` e a saída de áudio ainda precisam de comparação com Dolphin DSP LLE.

## Diagnóstico de carregamento e latência do disco

A compilação ARM64 build 50 acrescenta instrumentação opt-in ao DI, mantendo os valores padrão do runtime anterior. O executável instrumentado foi testado com a mesma imagem RVZ GYWEE9 e o mesmo blob GCBE.

| Teste | Taxa de leitura | Busca curta/longa | GX contabilizado no último retrace |
|---|---:|---:|---:|
| Build 50, padrão | 3 MB/s | 60/120 ms | 12.470.336 bytes aos 29,1 s |
| Build 50, ajuste intermediário | 6 MB/s | 10/20 ms | 29.156.672 bytes aos 29,0 s |
| Build 49, `GCRT_FAST_DISC=1` | sem latência realista; mínimo 50 µs por leitura | — | 41.589.984 bytes aos 30,1 s |

No teste padrão instrumentado, foram registrados 382 comandos DI, totalizando 12.393.056 bytes. O runtime identificou 82 buscas (55 curtas e 27 longas), somando 6,54 s de custo de busca modelado; a transferência somou 4,13 s. No ajuste de 6 MB/s e 10 ms, os mesmos 382 comandos e bytes resultaram em 1,09 s de busca e 2,06 s de transferência modeladas.

Esses valores são a soma dos atrasos programados em comandos assíncronos, não tempo de espera sequencial observado. Os logs situam uma concentração de leituras e buscas no trecho em que a emissão de GX desacelera; reduzir a latência deixa o jogo processar mais comandos gráficos dentro do mesmo intervalo. Isso é consistente com uma fase de carregamento/leitura, não com encerramento ou falha do tradutor.

A instrumentação adiciona três variáveis opcionais ao runtime:
- `GCRT_DISC_MBPS`: taxa decimal em MB/s; padrão 3.
- `GCRT_DISC_SEEK_MS`: busca base em ms; padrão 60 ms, dobrada para deslocamentos acima de 64 MiB.
- `GCRT_DI_TRACE=1`: registra timestamp, offset, tamanho e custo calculado de cada leitura.

Os valores padrão mantêm a fórmula original. O ajuste intermediário é apenas comparativo e **não foi definido como padrão**. `GCRT_FAST_DISC=1` continua reservado a testes: o próprio runtime alerta que alguns jogos reutilizam buffers assumindo o tempo da leitura, então não devemos eliminar a latência sem validar dados, sincronização, áudio e salvamento.

## Compilação instrumentada

- GitHub Actions run 50: sucesso; [diagnóstico de latência DI](https://github.com/gabrz2/HMRecompilerStudio/actions/runs/48194875981).
- GitHub Actions run 51: sucesso; [rastreamento de módulos REL](https://github.com/gabrz2/HMRecompilerStudio/actions/runs/48196409530).
- Build 50 headless ARM64: SHA-256 `bc14f3a4ad7c0143831b25b0adcdb4ce214ed7bf71fa0129042319fe04a585e4`.
- Build 51 headless ARM64: SHA-256 `be67ca217d60389f43249abaf8a7c520749324390f452813ca6e77b613c4e551`.
- Testes QEMU com RVZ GYWEE9 real e blob GCBE real; os testes de 30 s terminaram normalmente com exit code 0.


## Build 51 — estabilidade do OSLink e entrada simulada

O build 51 adiciona rastreamento opt-in da lista `__OSModuleInfoList`. Com a imagem GYWEE9 e o blob GCBE reais:

- O módulo `wlp1.rel` aparece como ID 2 em `0x8035cfa0`, versão 3, seis seções, com chave de código `7b56bf1efc7ff897`.
- A tradução dinâmica foi de 1.355 funções (1,86 s no teste com entrada simulada); o cache é reutilizado nas aparições seguintes.
- Durante a janela de 20–29 s, o rastreamento registrou quatro transições da lista entre zero e um módulo. Quando reaparece, é sempre o mesmo ID/endereço/chave; não houve tradução nova. A inspeção da origem confirmou que a sincronização é chamada pelos HLEs `OSNotifyLink` e `OSNotifyUnlink`; o log do build 51 não separava qual dos dois eventos ocorreu em cada transição.
- O teste com sequência de botões simulada terminou normalmente aos 30 s, com 25.645.952 bytes GX contabilizados e quatro fibers. Isso confirma que a entrada sintética chega ao runtime, mas não prova que a navegação de menus esteja correta.
- Um teste de 35 s com taxa de disco 6 MB/s e busca base de 10 ms avançou até 34,7 s e aproximadamente 60,4 MB GX antes de o limite externo desta sessão interromper o processo. Não houve marcador `headless: done`; portanto, esse teste não conta como concluído.

## Origem confirmada das notificações OSLink/OSUnlink

Na revisão do código upstream fixado em `gc-recomp` (`f0478559373feaa08deac2a4a5f117d978b6cf21`), os HLEs estão definidos em `runtime/src/cpu.cpp`:

- `hle_OSNotifyLink(gc_ctx*)` chama `modules_changed()`.
- `hle_OSNotifyUnlink(gc_ctx*)` também chama `modules_changed()`.
- `modules_changed()` executa o callback `module_sync`, quando registrado.
- `backend/modules.cpp`, em `enable_module_translation()`, registra a função de sincronização por `gcrt::set_module_sync(sync)`.

Assim, o rastro de mudanças da lista REL já observado está ligado ao caminho real de notificação do jogo; não é uma rotina independente que varre a lista em intervalos arbitrários. O que faltava era distinguir qual HLE originou cada chamada.

O build 52 introduz o rastreamento opcional `GCRT_OSLINK_TRACE=1` em torno dos dois HLEs. Ele registra tipo de evento, timestamp monotônico, LR e registradores r3–r6 antes de executar o mesmo `modules_changed()`. A instrumentação é desativada por padrão e não altera a semântica do callback nem do loader.

No teste build 52 de 60 s, o registro mostrou explicitamente a sequência OSNotifyLink → OSNotifyUnlink → OSNotifyLink para o mesmo ID 2 e o mesmo endereço `0x8035cfa0`. O primeiro unlink ocorre aos 19,0 s de jogo; os pares seguintes aparecem em torno de 20, 21, 24, 26, 38, 42, 54 e 58 s (valores aproximados do relógio do runtime). O LR de cada chamada aponta para os pontos de retorno dos caminhos OSLink e OSUnlink do DOL. Isso confirma que as mudanças não eram falsos positivos do monitor: o próprio fluxo de carregamento do jogo está notificando os dois eventos.

O build 52 também completou uma sessão headless QEMU de 60 s com uma sequência temporizada de botões. O jogo manteve quatro fibers e continuou emitindo GX; o runtime terminou com `headless: done after 60.0 s`. Nessa janela, só o REL ID 2 apareceu; `wlp0.rel` (ID 1) e `wlp2.rel` (ID 3) ainda não foram observados.

Uma segunda execução com entrada temporizada, desta vez por 120 s, também terminou normalmente (`headless: done after 120.0 s`), com quatro fibers, 254.558.368 bytes GX contabilizados e 5.026 draws no último retrace. Nenhum erro de tradução/relocação apareceu; a lista continuou alternando o mesmo REL ID 2. O runner aceita e injeta os botões no controle virtual, mas, por ser headless, ainda não permite confirmar visualmente qual tela ou opção foi selecionada.

**Próximo diagnóstico:** continuar a navegação automatizada e identificar em que etapa de jogo os módulos ID 1 e 3 são carregados, sem modificar a semântica do loader.



## Limites

- QEMU user-mode exercita o binário AArch64, mas não mede o desempenho real do RK3326.
- O headless decodifica GX, mas não renderiza a imagem na tela.
- SDL2/GLES, Wayland, áudio físico, controles, saves e desempenho no R36S permanecem sem validação.
- O teste de 30 s não chegou a demonstrar uma sessão interativa nem carregou ainda `wlp0.rel` e `wlp2.rel`.
- A imagem RVZ, DOL e RELs do usuário ficaram fora do GitHub.

**Conclusão:** primeiro boot headless real de GYWEE9 confirmado sob QEMU com o mesmo executável build 49 incluído no pacote Arch R. O intervalo de pouca atividade GX foi associado ao carregamento de dados e à latência modelada do disco. Ainda não é uma versão jogável confirmada no R36S.
