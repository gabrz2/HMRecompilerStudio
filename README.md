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
- Launcher SDL2/GLES compilado e validado como ELF64 AArch64.
- `gcdiscover`, `gcbe` e `gc-headless-gcbe` agora fazem parte do build ARM64 em preparação; a nova execução está no workflow `.github/workflows/r36s-native-build.yml`.
- O script `scripts/pretranslate-hmawl.sh` usa o DOL local, gera `symbols.txt` e pré-traduz `GYWEE9.gcbe` com SHA-1 conferido.
- A primeira inicialização, compatibilidade de DSP/áudio, GX, RELs, controles, dependências do Arch R e desempenho ainda precisam ser testados no hardware.

A contagem de candidatos a função é heurística e não representa uma análise CFG completa. A extração dos arquivos não significa que o jogo já esteja recompilado ou jogável no R36S.

## Validação conhecida da imagem de desenvolvimento

Imagem GameCube US identificada como `GYWEE9`:
- Título: Harvest Moon: A Wonderful Life.
- DOL: 3.060.224 bytes.
- SHA-1 do DOL extraído: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`.
- Módulos REL conhecidos: `wlp0.rel`, `wlp1.rel`, `wlp2.rel`.

Os hashes acima foram conferidos na execução de teste do parser RVZ Kotlin. O APK Debug 0.2.1 foi compilado com sucesso pelo GitHub Actions (run 38, commit `9e1f97c`) e inspecionado para confirmar as bibliotecas nativas Zstandard Android; isso valida o pacote de análise ISO/RVZ, não a execução do jogo recompilado.

## Auditoria dos módulos REL

Veja [docs/REL_MODULE_AUDIT.md](docs/REL_MODULE_AUDIT.md) para a validação de cabeçalhos, seções, endereços de patch e dependências dos três módulos. O relatório separa 32.668 registros de controle/relocação de 32.637 patches efetivos.

## Engenharia do port nativo

Consulte [docs/GC_RECOMP_INTEGRATION.md](docs/GC_RECOMP_INTEGRATION.md) para o fluxo gc-recomp/ARM64, tratamento de RELs e riscos de áudio/GX. O perfil estático medido do DOL, das funções e das jump tables está em [docs/HMAWL_BINARY_PROFILE.md](docs/HMAWL_BINARY_PROFILE.md). O passo a passo para gerar o primeiro blob AArch64 e executar triagem headless está em [docs/R36S_NATIVE_BUILD.md](docs/R36S_NATIVE_BUILD.md) e [scripts/build-hmawl-gcbe.sh](scripts/build-hmawl-gcbe.sh). O launcher SDL2/GLES está em [native-port](native-port). O build ARM64 inclui o launcher e as ferramentas gcdiscover/gcbe/headless; o script para gerar o cache local está em [scripts/pretranslate-hmawl.sh](scripts/pretranslate-hmawl.sh). O layout de execução e o script de inicialização estão em [docs/R36S_RUNTIME_LAYOUT.md](docs/R36S_RUNTIME_LAYOUT.md) e [run-hmawl.sh](run-hmawl.sh). A configuração inicial do jogo está em [game-config/README.md](game-config/README.md).

## Compilação

O workflow `.github/workflows/android-apk.yml` compila um APK Debug quando há alterações no app ou na configuração Gradle. A última compilação Android confirmada passou e gerou o artefato `hm-recompiler-studio-debug` em **Actions**. O binário é de depuração e ainda não é um pacote assinado para distribuição pública.

Ambiente: JDK 17, Android SDK 35, Gradle 8.9, Android Gradle Plugin 8.7.3 e Kotlin 1.9.24.

## Exportações

`Android/data/br.com.hmrecompilerstudio/files/HMRecompilerStudio/exports/`

O projeto não inclui a ISO/RVZ nem arquivos proprietários do jogo. O usuário seleciona a própria imagem no dispositivo.
