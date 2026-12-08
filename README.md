# HM Recompiler Studio — Android

Aplicativo Android para preparar a engenharia reversa e a futura recompilação de **Harvest Moon: A Wonderful Life (GameCube)** para o R36S.

## Estado atual — versão 0.2.1

### Correção 0.2.1\n- Dependência Zstandard trocada para o AAR Android, que inclui as bibliotecas JNI nativas necessárias; a build anterior usava o JAR JVM, sem o binário nativo Android.\n- Mensagens de falha agora exibem a cadeia de causas para facilitar o diagnóstico.\n\n### Implementado no aplicativo
- Seleção de ISO/RVZ pelo seletor de arquivos Android.
- Cópia da imagem para armazenamento interno e cálculo de SHA-256.
- Leitura de ISO sem compressão.
- Leitura de RVZ com Zstandard (tipo 5), tabelas raw/grupos e blocos packed/junk.
- Validação do cabeçalho GameCube e identificação de Game ID/título.
- Extração do executável principal `main.dol`.
- Leitura das seções text/data, BSS e entry point.
- Análise PowerPC inicial com contagem de instruções e candidatos heurísticos a função.
- Leitura da FST e extração de módulos `.rel`.
- Exportação do DOL, relatório TXT e ZIP dos módulos REL.

### Estado do port nativo
- Fonte do launcher SDL2/GLES e integração CMake com gc-recomp adicionadas em `native-port/`.
- Workflow para compilar em runner Linux ARM64 adicionado em `.github/workflows/r36s-native-build.yml`.
- Launcher nativo compilado com sucesso em runner Linux ARM64 e validado como ELF64 Machine AArch64. O artefato `hmawl-r36s-arm64-launcher` foi gerado no Actions run 5 (commit `8aee29a`).
- Ainda falta gerar a imagem `.gcbe` a partir do DOL deste jogo e executar a primeira inicialização. Boot, DSP/áudio, GX, RELs, controles, compatibilidade de bibliotecas e desempenho no R36S permanecem sem validação.

A contagem de candidatos a função é heurística e não representa uma análise CFG completa. A extração dos arquivos não significa que o jogo já esteja recompilado ou jogável no R36S.

## Validação conhecida da imagem de desenvolvimento

Imagem GameCube US identificada como `GYWEE9`:
- Título: Harvest Moon: A Wonderful Life.
- DOL: 3.060.224 bytes.
- SHA-1 do DOL extraído: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`.
- Módulos REL conhecidos: `wlp0.rel`, `wlp1.rel`, `wlp2.rel`.

Os hashes acima foram conferidos na execução de teste do parser RVZ Kotlin. O APK Debug 0.2.1 foi compilado com sucesso pelo GitHub Actions (run 38, commit `9e1f97c`) e inspecionado para confirmar as bibliotecas nativas Zstandard Android; isso valida o pacote de análise ISO/RVZ, não a execução do jogo recompilado.

## Engenharia do port nativo

Consulte [docs/GC_RECOMP_INTEGRATION.md](docs/GC_RECOMP_INTEGRATION.md) para o fluxo gc-recomp/ARM64, tratamento de RELs e riscos de áudio/GX. O perfil estático medido do DOL, das funções e das jump tables está em [docs/HMAWL_BINARY_PROFILE.md](docs/HMAWL_BINARY_PROFILE.md). O passo a passo para gerar o primeiro blob AArch64 e executar triagem headless está em [docs/R36S_NATIVE_BUILD.md](docs/R36S_NATIVE_BUILD.md) e [scripts/build-hmawl-gcbe.sh](scripts/build-hmawl-gcbe.sh). O launcher SDL2/GLES experimental está em [native-port](native-port) e pode ser compilado por [scripts/build-hmawl-frontend.sh](scripts/build-hmawl-frontend.sh). O layout de execução e o script de inicialização estão em [docs/R36S_RUNTIME_LAYOUT.md](docs/R36S_RUNTIME_LAYOUT.md) e [run-hmawl.sh](run-hmawl.sh). A configuração inicial do jogo está em [game-config/README.md](game-config/README.md).

## Compilação

O workflow `.github/workflows/android-apk.yml` compila um APK Debug quando há alterações no app ou na configuração Gradle. A última compilação Android confirmada passou e gerou o artefato `hm-recompiler-studio-debug` em **Actions**. O binário é de depuração e ainda não é um pacote assinado para distribuição pública.

Ambiente: JDK 17, Android SDK 35, Gradle 8.9, Android Gradle Plugin 8.7.3 e Kotlin 1.9.24.

## Exportações

`Android/data/br.com.hmrecompilerstudio/files/HMRecompilerStudio/exports/`

O projeto não inclui a ISO/RVZ nem arquivos proprietários do jogo. O usuário seleciona a própria imagem no dispositivo.
