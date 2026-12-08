# Caminho de integração com gc-recomp

Este documento separa o aplicativo Android de preparação do port nativo que será executado no R36S.

## Arquitetura escolhida

- **HM Recompiler Studio (Android):** importa a ISO/RVZ fornecida pelo usuário, identifica o disco e extrai DOL/RELs para análise.
- **Ferramentas gc-recomp (Linux AArch64):** descobrem funções e recompilam o DOL PowerPC para C ou código de máquina AArch64.
- **Runtime gcrt + Starlet:** fornece memória, CPU, threads, dispositivos GameCube, gráficos e áudio.
- **Frontend SDL2/GLES:** apresenta o jogo no Linux do handheld.

O APK Android não é o runtime do jogo. A meta de execução é o sistema Linux/Arch R do R36S.

## Fluxo de trabalho

1. No HM Recompiler Studio, importar a cópia própria do disco e exportar `main.dol`.
2. No ambiente Linux AArch64 com gc-recomp e submódulos, compilar as ferramentas host e executar `gcdiscover --dol main.dol --out symbols.txt`.
3. Executar `gcrecomp --dol main.dol --symbols symbols.txt --out generated` para produzir a versão C de referência. Para a backend AArch64, compilar/usar `gcbe` conforme o projeto upstream.
4. Executar primeiro o caminho headless para registrar falhas de instrução, funções desconhecidas, dispositivos e DSP.
5. Só depois ativar o frontend SDL2/GLES e testar vídeo, controles, áudio e salvamento no R36S.

Exemplo de configuração de desenvolvimento do upstream:

```sh
cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/host
ctest --test-dir build/host

gcdiscover --dol main.dol --out symbols.txt
gcrecomp --dol main.dol --symbols symbols.txt --config game.cfg --out generated
```

O gc-recomp também documenta `GC_GAME_DOL`, `GC_GAME_SYMBOLS` e `GC_GAME_CONFIG` para construir um runner headless. O frontend de port requer `GC_FRONTEND=ON`, SDL2 e Starlet GLES; builds cruzados usam um `gcrecomp` previamente compilado como ferramenta host.

## Funções e símbolos

Não usar a lista heurística de candidatos do relatório Android como se fosse uma tabela definitiva de funções. O `gcdiscover` do gc-recomp é a ferramenta apropriada: percorre chamadas/tail calls, resolve jump tables e escreve o formato dtk `symbols.txt`. A lista `hmawl` pode ser usada como referência complementar, mas seu estado é WIP.

## Módulos REL

O jogo possui `wlp0.rel`, `wlp1.rel` e `wlp2.rel`. O upstream gc-recomp descreve tradução dinâmica de módulos no momento em que o Dolphin OS executa `OSLink`: o runtime observa o módulo já ligado, monta uma imagem nas posições carregadas e traduz as seções naquele endereço. Portanto, a extração REL do APK é útil para inspeção e hashes, mas não equivale a recompilar os RELs antecipadamente.

O projeto `hmawl` informa que o DOL US tem correspondência byte a byte, mas que os RELs recompilados ainda não correspondem 100% aos originais. Isso deve ser tratado como fonte parcial, não como código-fonte completo pronto.

## Riscos de compatibilidade a resolver

- **DSP/áudio:** confirmar o hash e o protocolo do microcódigo carregado pelo jogo. O upstream documenta JAudio early (Luigi's Mansion) e JASystem (Sunshine); não há confirmação ainda de que o microcódigo de Harvest Moon seja compatível.
- **GX/vídeo:** validar os comandos GX, framebuffer, VI e cópias EFB/XFB no R36S.
- **OS/threads:** testar scheduler, interrupções, alarmes, memória e chamadas de contexto do Dolphin OS.
- **REL:** validar OSLink/OSUnlink e relocations dos três módulos.
- **Desempenho:** medir a taxa de quadros e gargalos na CPU/GPU real do R36S; não presumir desempenho jogável antes do teste.

## Licenças e distribuição

gc-recomp e Starlet são GPL-3.0 segundo os repositórios upstream. O projeto de port deve manter avisos/licenças e não distribuir DOL, REL, ISO, RVZ, assets ou outros dados proprietários do jogo. O usuário fornece sua própria cópia legal do disco.
