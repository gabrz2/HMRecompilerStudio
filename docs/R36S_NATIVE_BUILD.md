# Build nativo AArch64 para Harvest Moon: A Wonderful Life

O launcher gráfico SDL2/GLES para Linux AArch64 já foi compilado e validado como ELF AArch64. O próximo alvo técnico é traduzir o DOL GYWEE9 para uma imagem de código AArch64 (HarvestMoonAWL.gcbe) e fazer o primeiro teste headless/boot. Este fluxo usa a cópia local do usuário e não envia DOL/ISO/RVZ ao GitHub.

## Requisitos

- Linux AArch64 (aarch64 ou arm64), como Arch Linux ARM/R36S ou Debian/Ubuntu AArch64.
- Git, CMake 3.21+, Ninja, Clang/Clang++ compatível com C++17 e Python 3. O checkout gc-recomp fixado usa `__builtin_rotateleft32`, então este build usa Clang em vez do GCC.
- Memória e armazenamento livres suficientes para clonar e compilar gc-recomp + Starlet. Use JOBS=1 ou JOBS=2 em dispositivos limitados.

Debian/Ubuntu:
```sh
sudo apt update
sudo apt install -y git cmake ninja-build build-essential clang python3 libsdl2-dev libgles2-mesa-dev libegl1-mesa-dev
```

Arch Linux ARM:
```sh
sudo pacman -Syu --needed git cmake ninja clang python sdl2 mesa
```

No Android, o ambiente precisa ser Linux AArch64 dentro de Termux/proot (não apenas Android puro). O build precisa acessar uma árvore de arquivos persistente e ter espaço livre.

## Gerar imagem AArch64 e fazer triagem inicial

Copie o DOL extraído para o ambiente Linux, por exemplo ~/hm-work/main.dol. Mantenha a ISO/RVZ original disponível para o teste de inicialização.

Na raiz do checkout HMRecompilerStudio:
```sh
bash scripts/build-hmawl-gcbe.sh ~/hm-work/main.dol ~/hm-work/HarvestMoon.rvz 30
```

Este é o fluxo de diagnóstico por linha de comando; o launcher gráfico também consegue traduzir o DOL do disco no primeiro uso. Sem a segunda opção, o script constrói as ferramentas, descobre as funções e gera o blob traduzido, sem iniciar o jogo:
```sh
bash scripts/build-hmawl-gcbe.sh ~/hm-work/main.dol
```

Variáveis úteis:
```sh
JOBS=1 HM_WORK=~/hm-build bash scripts/build-hmawl-gcbe.sh ~/hm-work/main.dol
```

Saídas em build-hmawl/output/:
- symbols.txt: símbolos descobertos pelo gcdiscover upstream.
- HarvestMoonAWL.gcbe: código traduzido para AArch64.
- gcdiscover.log e gcbe.log: relatórios de descoberta/tradução.
- headless.log: resultado do primeiro teste sem vídeo/áudio de saída.
- saves/ e cache/: dados do teste/runtime.

## O que o primeiro teste deve responder

1. O gcdiscover consegue percorrer o DOL e gerar a lista de funções?
2. O gcbe consegue traduzir as instruções e gerar o blob sem funções/instruções inválidas?
3. O runtime inicia o disco e executa o boot do jogo?
4. Qual é a primeira falha: endereço não mapeado, instrução, HLE ausente, DSP/microcódigo, GX, OS/threads ou REL?
5. O runtime observa OSLink/OSUnlink e traduz os módulos REL depois de ligados?

O script gera diagnóstico; não altera nem recompila os módulos REL offline. O gc-recomp traduz módulos ligados dinamicamente através do mecanismo de OSLink quando o jogo carrega os módulos. Não presumir que isso esteja validado neste título até o teste confirmar.

## Construir o frontend gráfico para R36S

Depois de instalar as dependências SDL2 e OpenGL ES 3.1 do sistema, rode:

```sh
bash scripts/build-hmawl-frontend.sh
```

O alvo cria native-port/hmawl_port usando o frontend oficial SDL2/GLES do gc-recomp. O launcher lê a ISO/RVZ fornecida pelo usuário e traduz o DOL no primeiro lançamento; o runtime observa o carregamento dinâmico dos RELs por OSLink. Execute a partir da raiz do projeto:

```sh
./build-hmawl-frontend/hmawl_port /caminho/jogo.rvz ./SAVES ./SHADER_CACHE
```

O launcher usa EFB height 480 como baseline NTSC inicial; confirme o render mode específico do título. A presença do executável não confirma compatibilidade de DSP/GX ou desempenho.


## Resultado confirmado da compilação do launcher

Em 8 de dezembro de 2026, o workflow **Build R36S ARM64 frontend** (run 5) terminou com sucesso:
- Repositório: HMRecompilerStudio, commit `8aee29ae983320d26ddc0b83f26339f128d961bb`.
- Runner: Linux ARM64 (Ubuntu 24.04 ARM).
- Compilador: Clang/Clang++.
- Resultado: `hmawl_port`, ELF 64-bit PIE, machine `AArch64`.
- Artefato: `hmawl-r36s-arm64-launcher`, 1.141.896 bytes no ZIP do Actions; executável extraído com 2.628.168 bytes.
- SHA-256 do executável: `4f01b5d2e98477265648156eb78268b001925c80e6dd7e87ccb1b35160b03c1f`.

A verificação `ldd` no runner encontrou SDL2, GLESv2, libc/libstdc++, ALSA/PulseAudio e dependências opcionais do SDL2 para X11/Wayland/GBM. A imagem Arch R específica do R36S ainda não foi testada; confirme no aparelho que as bibliotecas compartilhadas exigidas estão presentes e que o driver oferece OpenGL ES 3.1. Um `ldd` sem dependências ausentes é necessário, mas não suficiente para confirmar compatibilidade gráfica.

O pacote portátil preparado fora do repositório inclui o executável, `run-hmawl.sh` e o perfil inicial `game.cfg`. Ele não inclui DOL, REL, ISO nem RVZ do jogo.

**Limite deste resultado:** foi compilado e identificado o launcher Linux AArch64. O DOL GYWEE9 ainda não foi traduzido em uma imagem `.gcbe` neste ambiente, e não houve teste de inicialização no R36S. Portanto, isto não deve ser chamado de port jogável.

## Depois da triagem

O teste headless não apresenta vídeo nem áudio. Quando o boot passar e os primeiros erros estiverem resolvidos, será necessário construir o frontend SDL2/OpenGL ES 3.1, mapear os controles do R36S, validar o DSP de Harvest Moon e medir desempenho real.

A geração de HarvestMoonAWL.gcbe é uma etapa de recompilação, não uma declaração de que o jogo já é jogável.
