# HM Recompiler Studio

Ferramentas de preparação e recompilação experimental de **Harvest Moon: A Wonderful Life (GameCube US, GYWEE9)** para R36S/Arch R.

## Aplicativo Android — versão 0.2.1

- Importação de ISO/RVZ usando o seletor de arquivos Android.
- Descompressão RVZ/Zstandard com o pacote JNI Android.
- Identificação do disco e validação do cabeçalho GameCube.
- Extração do main.dol e dos módulos REL.
- Relatório técnico com SHA-256, seções DOL, BSS, entry point e análise PowerPC.
- Exportação do DOL, relatório TXT e ZIP de módulos REL.

O APK 0.2.1 passou no GitHub Actions e inclui as bibliotecas nativas Zstandard para Android. A leitura do RVZ foi confirmada com a imagem GYWEE9: DOL SHA-1 `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374` e três RELs extraídos com os hashes de referência.

## Auditoria binária

- DOL: 3.060.224 bytes; entry point `0x80003154`; BSS `0x802E8E00 + 0x641A0`.
- 584.304 instruções no código do DOL.
- 12.718 inícios de função heurísticos no CSV CFG; união de intervalos cobre 582.468 instruções (99,686% do código text).
- 247 jump tables com 6.457 entradas.
- Os três RELs têm cabeçalhos/tabelas consistentes, 32.637 relocations efetivas e dependências cruzadas mapeadas. A auditoria confirmou zero erros de limites/endereços no conjunto fornecido.

Detalhes:
- [Perfil do DOL e descoberta de funções](docs/HMAWL_BINARY_PROFILE.md)
- [Auditoria dos três RELs](docs/REL_MODULE_AUDIT.md)
- [Integração gc-recomp e runtime](docs/GC_RECOMP_INTEGRATION.md)

## Ferramentas nativas ARM64

O workflow [Build R36S ARM64 toolchain](.github/workflows/r36s-native-build.yml) compila e empacota quatro executáveis Linux AArch64:

- `gcdiscover`: descobre funções e gera `symbols.txt`.
- `gcbe`: traduz o DOL PowerPC para um blob GCBE de código AArch64.
- `gc-headless-gcbe`: triagem do boot sem renderização/áudio de saída.
- `hmawl_port`: launcher SDL2/OpenGL ES.

O pacote também inclui scripts, configuração inicial, auditoria REL e diagnóstico do ambiente Arch R. O build verificado em runner ARM64 é uma compilação de ferramentas; não significa que o DOL de Harvest Moon já foi traduzido ou que o jogo iniciou no R36S.

### Fluxo de pré-tradução local

Com o pacote Arch R extraído em `/storage/roms/ports/`, o RVZ na pasta HMAWL e o DOL disponível para pré-tradução:

```sh
bash scripts/pretranslate-hmawl.sh ./main.dol
bash scripts/run-hmawl-headless.sh ./HarvestMoon.rvz 30
bash run-hmawl.sh ./HarvestMoon.rvz
```

A primeira etapa verifica o SHA-1 do DOL GYWEE9, executa gcdiscover e usa gcbe para criar `SHADER_CACHE/GYWEE9.gcbe`. O arquivo gerado passa por `scripts/validate-gcbe.py`, que confere cabeçalho, versão, flags, hash, limites das tabelas, funções, imports e relocations. Também é possível pré-traduzir no Debian AArch64 do celular e copiar `symbols.txt` + `SHADER_CACHE/GYWEE9.gcbe` para o R36S. Os arquivos do jogo permanecem locais; não são enviados ao GitHub.

O launcher depende de SDL2 e OpenGL ES 3.1 e ainda precisa ser testado no Arch R específico do R36S. A primeira triagem headless deve revelar o primeiro bloqueio de boot, DSP/áudio, GX, OSLink ou REL.

## Auditoria dos módulos REL\n\nA análise local dos arquivos enviados encontrou 32.637 relocations efetivas nos três RELs, sem erros estruturais. `wlp0.rel` e `wlp1.rel` importam `wlp2.rel`; os três também importam o DOL principal. Veja [o relatório detalhado](docs/REL_AUDIT_GYWEE9.md). O runtime gc-recomp possui tradução dinâmica de módulos ligados por OSLink, mas isso ainda não foi validado durante a execução deste jogo.\n\n## Integração com Arch R / PortMaster

O pacote de instalação manual segue o layout do Arch R, carrega `control.txt`/`mod_ArchR.txt`, usa `get_controls`, Wayland, PulseAudio e fullscreen via `pm_platform_helper`. A documentação está em [docs/ARCHR_PORTMASTER.md](docs/ARCHR_PORTMASTER.md). O frontend usa GLES 3.1; isso não exige OpenGL desktop nem Vulkan.

## Estado real do port

<badge color="warning">Experimental — ainda não jogável confirmado</badge>

Já estão compilados o launcher ARM64 e o conjunto de ferramentas para descoberta, tradução e teste headless. Ainda falta gerar o blob GCBE a partir do DOL GYWEE9 no ambiente Linux ARM64, executar o boot headless com a imagem do usuário e depois testar vídeo, áudio, controles e desempenho no R36S.

O projeto não distribui ISO/RVZ, DOL, REL, assets nem conteúdo proprietário do jogo.
