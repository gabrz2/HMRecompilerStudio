# Primeira triagem de runtime — GYWEE9 em QEMU AArch64

## Configuração

- Runtime: `gc-headless-gcbe` AArch64 produzido pelo workflow R36S.
- Emulação de sistema: QEMU user-mode AArch64 em host Linux x86-64, com sysroot glibc 2.35.
- Entrada: RVZ GYWEE9 original fornecido pelo usuário.
- Cache: GCBE real de 20.637.936 bytes, SHA-256 `6b73fc7130d8692fd3d3b3cc346b76e30d2e1694b6bba4ebc91a3163631bd049`.
- Não foi usada saída gráfica ou captura de tela; o backend GX executou o decode do stream em modo headless.

## Resultado observado

O runtime informou:
- `gcrt: booting GYWEE9, entry 80003154, 12157 functions`
- Primeiro framebuffer: 640×448, stride 1280.
- Quatro fibers ativos durante a sequência de renderização.
- Um módulo REL, ID 2 (`wlp1.rel`), foi detectado e traduzido dinamicamente: 1.355 funções, 1,77 s no host QEMU.
- No teste curto de 10 segundos, o headless terminou com `headless: done after 10.0 s`.
- No teste prolongado, o runtime avançou até 34,1 segundos de tempo de jogo, 2.018 retraces/fields e 1.290 draws GX antes do limite externo de execução do teste. Nenhuma mensagem fatal foi observada antes da interrupção.

## DSP / áudio

Foi reportado:
- Init code `d3d8d1ad` não reconhecido como uma das rotinas de inicialização modeladas; o DSP usa o handshake de boot ROM como fallback.
- Microcódigo carregado `64bc6168`, tamanho 6.624 bytes, entry `0x0010`, identificado como **early AX**.
- O repositório Starlet tem um modelo de early AX para o mesmo hash, e os comandos AX foram observados em execução.

A presença do modelo AX é um bom sinal, mas a inicialização de áudio deste título, a reprodução audível e a sincronização ainda não foram validadas. O teste headless não grava áudio por padrão.


## Saída de áudio observada

Uma captura headless posterior com `GCRT_WAV` produziu WAV estéreo, PCM 16-bit, 32 kHz, com 33,38 s de amostras válidas. A análise dos buffers encontrou os primeiros samples não nulos a partir de aproximadamente 24,5 s; no trecho total, 26,53% dos valores eram não zero, RMS global 1.078 e pico 17.573. Os primeiros 20 s de outra captura estavam zerados, antes da fase de áudio com vozes. Isso confirma que o caminho DSP/AX → AI DMA → sink WAV emite dados não nulos em parte da execução. Não foi feita avaliação auditiva/qualitativa, nem comparação do som com o console original; sincronização e áudio no R36S continuam pendentes.

## Interpretação correta

Este resultado é mais forte que uma simples compilação: o GCBE real foi carregado, o DOL GYWEE9 iniciou no entry point, GX processou comandos e um REL foi recompilado dinamicamente. Isso ainda não demonstra que o jogador chegou ao menu/tela de título, que a imagem foi exibida corretamente, que todos os RELs serão carregados, nem que áudio/controles/salvamento estejam funcionais.

O teste prolongado foi encerrado pelo limite externo de execução do QEMU; não terminou de forma natural nem deve ser interpretado como boot completo. O próximo passo permanece testar o launcher gráfico no R36S/Arch R e coletar `/var/log/exec.log`, `headless.log` (se executado) e `archr-diagnostic.txt`.
