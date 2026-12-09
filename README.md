# HM Recompiler Studio

Ferramentas de preparação e recompilação experimental de **Harvest Moon: A Wonderful Life — GameCube US, GYWEE9** para R36S/Arch R.

## Aplicativo Android 0.2.1

- Importa ISO/RVZ pelo seletor Android.
- Descomprime RVZ/Zstandard com JNI nativo Android.
- Identifica o disco GameCube.
- Extrai o main.dol e os três módulos REL.
- Gera relatório técnico e exporta DOL, TXT e ZIP dos RELs.

A leitura do RVZ GYWEE9 foi confirmada. O DOL extraído possui SHA-1 `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`; os três RELs também conferem com os hashes de referência.

## Auditoria já realizada

- DOL: 3.060.224 bytes; entry point `0x80003154`; BSS `0x802E8E00 + 0x641A0`.
- Código: 584.304 instruções PowerPC.
- Descoberta heurística local: 12.718 inícios de função; 99,686% da região text coberta pela união dos intervalos.
- 247 jump tables, com 6.457 entradas.
- Três RELs v3 estruturalmente válidos, com 32.637 relocations efetivas e zero erros de limites/endereços no conjunto enviado.
- Dependências: wlp0 e wlp1 referenciam wlp2; todos também referenciam o DOL principal.

Relatórios: [perfil do DOL](docs/HMAWL_BINARY_PROFILE.md), [auditoria REL](docs/REL_MODULE_AUDIT.md).

## Ferramentas nativas ARM64

O workflow [Build R36S ARM64 toolchain](.github/workflows/r36s-native-build.yml) compila:
- `gcdiscover`: descobre funções no DOL;
- `gcbe`: traduz código PowerPC para blob AArch64 GCBE;
- `gc-headless-gcbe`: permite triagem do boot sem renderização/áudio de saída;
- `hmawl_port`: launcher SDL2/OpenGL ES.

A compilação usa um runner Ubuntu 22.04 ARM64 (glibc 2.35) para reduzir a versão mínima da libc exigida pelo pacote. O workflow valida dependências, sintaxe, metadados e executa um smoke test de gcdiscover + gcbe com um DOL sintético. Além do smoke test sintético, o DOL real GYWEE9 foi traduzido localmente em host Linux x86-64 usando somente ferramentas compiladas pelo Actions; o DOL não foi enviado ao GitHub.

## Instalação manual Arch R / PortMaster

O artefato de Actions `hmawl-r36s-archr-portmaster` é empacotado com um script de entrada e a pasta minúscula `hmawl/`, seguindo o layout PortMaster. Copie:
- `Harvest Moon A Wonderful Life.sh` para `/storage/roms/ports/`;
- `hmawl/` para `/storage/roms/ports/hmawl/`.

Coloque sua imagem original em `hmawl/HarvestMoon.rvz`. Para pré-traduzir no próprio R36S, coloque também o `main.dol` em `hmawl/` e rode o port. Alternativamente, gere `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe` em outro Linux AArch64 e copie os dois resultados para `hmawl/`; nesse caso o DOL separado não é necessário no R36S.

Veja [guia Arch R](docs/ARCHR_PORTMASTER.md) e [passos de pré-tradução](docs/R36S_NATIVE_BUILD.md).

## Primeira recompilação real do DOL GYWEE9

O DOL real passou por `gcdiscover` e `gcbe` em um host Linux x86-64. Foram traduzidas 12.157 funções para um blob GCBE AArch64 de 20.637.936 bytes, com 42 imports, 29.650 relocations e zero instruções inválidas reportadas. O cabeçalho, SHA-1 do DOL, offsets, funções, imports e relocations foram validados. A análise comparativa e as ressalvas estão em [GYWEE9_REAL_TRANSLATION.md](docs/GYWEE9_REAL_TRANSLATION.md). O pacote local pré-traduzido contém apenas símbolos, blob e logs — sem DOL, REL ou RVZ.

## Latência de leitura do disco (DI)

O build 50 adiciona diagnóstico opcional do modelo de leitura do disco, sem alterar os padrões: 3 MB/s, busca de 60/120 ms. Para experimentos, `GCRT_DISC_MBPS`, `GCRT_DISC_SEEK_MS` e `GCRT_DI_TRACE=1` permitem variar e registrar esses custos. Em QEMU, 6 MB/s e 10 ms de busca aumentaram em cerca de 2,3× o fluxo GX processado aos 29 s, mas isso ainda não foi validado no R36S físico e não foi adotado como padrão. Veja [medição de latência DI](docs/QEMU_HEADLESS_GYWEE9.md#diagnostico-de-carregamento-e-latencia-do-disco).

## Carregamento dinâmico dos RELs

O rastreamento de runtime da build 51 observou `wlp1.rel` (ID 2) sendo ligado, removido da lista e ligado novamente no mesmo endereço. Nesse boot inicial de 30 s ainda não apareceram IDs 1 e 3 (`wlp0.rel`/`wlp2.rel`). As três referências de `wlp1` para `wlp2` continuam no handler unresolved até o módulo de destino ser ligado; o SDK reaplica as relocações dos módulos já carregados quando um novo REL entra na lista. Isso não indica, por si só, um erro no loader, mas os outros módulos precisam de validação em uma fase que os carregue. Detalhes em [rastreamento REL e boot QEMU](docs/QEMU_HEADLESS_GYWEE9.md).

## Áudio em headless

A captura WAV do build 49 (27,93 s armazenados) ficou silenciosa nos primeiros 20 s e apresentou amostras não-zero no trecho final; isso confirma atividade da saída AI, mas não fidelidade auditiva.

## Limites atuais

<badge color="warning">Experimental — ainda não é um port jogável confirmado</badge>

O launcher e as ferramentas ARM64 compilam; o DOL real foi traduzido e validado em host x86-64. O runtime ARM64 também executou a RVZ real durante 30 segundos sob QEMU user-mode: XFB 640×448, pelo menos 1.643 campos aos 29,2 s, 1.092 draws e 12,8 MB de fluxo GX e tradução dinâmica de `wlp1.rel` (1.355 funções), com um ciclo de unload/reload observado na lista do SDK; `wlp0.rel` e `wlp2.rel` ainda não foram observados nesse boot. O DSP usou fallback do boot ROM para o init `d3d8d1ad` e depois carregou early AX (`64bc6168`), que possui modelo Starlet; o PCM teve amostras não-zero, mas a fidelidade do áudio ainda precisa de comparação. Ainda falta testar vídeo SDL2/GLES, áudio/DSP, os outros RELs, controles e desempenho no R36S físico. Veja [relatório do boot QEMU](docs/QEMU_HEADLESS_GYWEE9.md) e [análise DSP](docs/DSP_BRINGUP_GYWEE9.md).

Nenhum ISO/RVZ, DOL, REL, save ou asset proprietário é distribuído pelo repositório ou pelo artefato. O usuário deve fornecer seus próprios arquivos do jogo.
