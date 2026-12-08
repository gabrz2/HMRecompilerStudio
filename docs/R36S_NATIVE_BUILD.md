# Build nativo AArch64 para Harvest Moon: A Wonderful Life

O launcher gráfico SDL2/GLES e as ferramentas gcdiscover, gcbe e gc-headless-gcbe já foram compilados e validados como ELF AArch64 em um runner Linux ARM64. O próximo alvo técnico é executar a pré-tradução do DOL GYWEE9 no ambiente ARM64 com os arquivos locais do usuário e fazer a primeira triagem headless. O DOL/ISO/RVZ não é enviado ao GitHub.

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

Use o pacote `hmawl-r36s-arm64-toolchain` do GitHub Actions. Copie o `main.dol` extraído para a pasta do pacote e mantenha a ISO/RVZ original disponível para a triagem.

Na pasta do pacote ARM64:
```sh
bash scripts/pretranslate-hmawl.sh ./main.dol
bash scripts/run-hmawl-headless.sh ./HarvestMoon.rvz 30
```

O pacote já contém as ferramentas compiladas. O script de pré-tradução verifica o SHA-1 do DOL GYWEE9, roda `gcdiscover`, gera `symbols.txt` e usa `gcbe` para escrever `SHADER_CACHE/GYWEE9.gcbe`.
```sh
bash scripts/pretranslate-hmawl.sh ~/hm-work/main.dol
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

## Inventário estático do DOL GYWEE9

O DOL enviado para esta etapa tem SHA-1 `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`, igual ao executável de referência analisado anteriormente. O cabeçalho confirma entry point `0x80003154` e BSS `0x802E8E00 + 0x641A0`.

A análise estática local encontrou:
- 2.337.216 bytes em seções `text` (584.304 palavras/instruções PowerPC).
- 12.718 inícios candidatos a função: 9.898 por referências fortes, 2.473 por ponteiros em dados e 347 por lacunas restantes.
- 582.468 de 584.304 instruções cobertas pela união dos intervalos (99,686%, arredondado para 99,7%).
- 247 tabelas de salto registradas, com 6.457 entradas no total.
- Um único `bctr` permanece pendente de classificação, em `0x80235DA0` dentro da função `0x80235D7C`; a sequência anterior carrega CTR a partir de r12. Isso demonstra transferência indireta pelo CTR, mas não prova que exista uma tabela switch ausente.
- 27 funções sinalizadas com palavra zero durante a exploração heurística.

Esses números medem descoberta estrutural, não a qualidade nem a completude da recompilação. O gcdiscover upstream continua sendo a etapa necessária para gerar o mapa de símbolos no formato aceito pelo gcbe; a cobertura heurística local não substitui esse mapa.

## Auditoria dos módulos REL extraídos

A auditoria estrutural dos três RELs extraídos do disco US GYWEE9 confirmou os seguintes dados. O script `scripts/analyze-rel.py` lê cabeçalho, tabela de seções, BSS, tabela de imports e fluxos de relocação sem alterar os arquivos.

| Módulo | ID REL | Seções | Código executável | Seções inicializadas | BSS | SHA-1 |
|---|---:|---:|---:|---:|---:|---|
| wlp0.rel | 1 | 22 | 192.280 B | 232.068 B | 0x4144 | `cf82697ee0d50ce11602b2b531e844f3d68c7318` |
| wlp1.rel | 2 | 22 | 287.060 B | 311.568 B | 0x4AF4 | `509f77d903c89472be5590d45ddf65ddb2e93055` |
| wlp2.rel | 3 | 21 | 137.344 B | 176.783 B | 0x304 | `a160e6651fd50af8471a487b9a187044f683427c` |

### Dependências observadas nas tabelas de import

- Os três módulos importam o módulo 0, que corresponde ao executável principal (DOL).
- Os três módulos possuem relocação interna/self-relocation (cada um importa seu próprio ID).
- wlp0.rel e wlp1.rel também importam o módulo 3 (wlp2.rel).
- wlp2.rel não apresenta import de wlp0.rel nem de wlp1.rel.

Os fluxos foram terminados por registros `R_DOLPHIN_END`. Os registros de relocação encontrados incluem `ADDR32` (1), `ADDR16_LO` (4), `ADDR16_HA` (6), `REL24` (10), `R_DOLPHIN_NOP` (201), `R_DOLPHIN_SECTION` (202) e `R_DOLPHIN_END` (203). A quantidade por módulo e por import pode ser reproduzida executando:

```sh
python3 scripts/analyze-rel.py /caminho/wlp0.rel /caminho/wlp1.rel /caminho/wlp2.rel --json rel-audit.json
```

### Implicação para a recompilação

Os RELs não são apenas blobs independentes que possam ser concatenados ao DOL. Eles possuem seções relocáveis e dependências explícitas com o DOL e com wlp2.rel. O caminho prioritário é preservar o carregamento dinâmico do jogo e a semântica de OSLink/OSUnlink no runtime, traduzindo as seções executáveis e aplicando as relocations conforme o módulo é carregado. Não se deve considerar os RELs integrados até que o log do runtime confirme a carga dos IDs 1, 2 e 3 e a resolução das referências externas.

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
