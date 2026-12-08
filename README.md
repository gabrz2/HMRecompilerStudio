# HM Recompiler Studio — Android

Aplicativo Android para preparar a engenharia reversa e a futura recompilação de **Harvest Moon: A Wonderful Life (GameCube)** para o R36S.

## Versão 0.2.0 — importação, inspeção e extração

### Implementado
- Seleção de ISO/RVZ pelo seletor de arquivos do Android.
- Cópia temporária em blocos e cálculo SHA-256 da imagem.
- Leitura de ISO sem compressão e RVZ com Zstandard (tipo 5).
- Parser RVZ com tabelas raw/grupos, dados packed e gerador LFG para blocos de padding.
- Validação do cabeçalho GameCube e identificação de Game ID/título.
- Extração do `main.dol`.
- Leitura das seções text/data, BSS e entry point.
- Análise inicial das instruções PowerPC e candidatos heurísticos a função.
- Leitura da FST e extração de módulos `.rel`.
- Exportação de `main.dol`, relatório TXT e ZIP dos módulos REL.

### Ainda não implementado
- Descompilação/decompilação completa do código do jogo.
- Integração do `gc-recomp` e do runtime Starlet.
- Tradução PowerPC → ARM64.
- Relink/recompilação dos módulos REL.
- Runtime de áudio/GX específico do Harvest Moon.
- Geração do pacote executável final para R36S.

A contagem de funções atual é heurística e não substitui o descobridor CFG completo do `gc-recomp`.

## Verificação com a imagem RVZ de desenvolvimento

A versão foi executada contra a imagem de desenvolvimento `GYWEE9`:
- Game ID identificado: `GYWEE9`.
- Título identificado: `Harvest Moon: A Wonderful Life`.
- `main.dol` extraído: 3.060.224 bytes.
- SHA-1 do DOL extraído: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`.
- Três módulos REL extraídos: `wlp0.rel`, `wlp1.rel`, `wlp2.rel`.

Esses testes validam a leitura da imagem e a extração dos arquivos. Não validam ainda a recompilação ou execução do jogo no R36S.

## Compilação

O workflow `.github/workflows/android-apk.yml` compila um APK Debug automaticamente em cada push para `main`, em pull requests ou manualmente. Abra **Actions → Build Android APK** e baixe o artefato `hm-recompiler-studio-debug` quando a execução terminar com sucesso.

Ambiente: JDK 17, Android SDK 35, Gradle 8.9 e Android Gradle Plugin 8.7.3. O APK Debug é para teste; ainda não é uma versão assinada para distribuição pública.

## Saídas

`Android/data/br.com.hmrecompilerstudio/files/HMRecompilerStudio/exports/`

O app processa somente a imagem que o usuário seleciona. O projeto-fonte não inclui a ISO/RVZ nem arquivos proprietários do jogo.
