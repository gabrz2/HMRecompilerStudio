# Build e teste nativo ARM64 — Harvest Moon: A Wonderful Life

O workflow **Build R36S ARM64 toolchain** compila e empacota quatro executáveis Linux AArch64: `gcdiscover`, `gcbe`, `gc-headless-gcbe` e `hmawl_port`. O pacote `hmawl-r36s-arm64-toolchain` também contém os scripts de pré-tradução, triagem e inicialização.

## Ambiente compatível

O pacote é compilado em Ubuntu 24.04 ARM64 com Clang e glibc. O R36S/Arch R é o destino pretendido, mas ainda não foi testado no hardware. O sistema precisa fornecer as bibliotecas compartilhadas SDL2, GLESv2/EGL, libstdc++ e dependências do SDL2. O pacote também pode ser executado em Debian AArch64 via Termux/proot. Android/Bionic puro não é o ambiente esperado para estes ELF Linux.

## Preparar a pasta

1. Baixe o artefato `hmawl-r36s-arm64-toolchain` na execução mais recente do GitHub Actions.
2. Extraia todo o conteúdo, preservando a pasta `scripts/` e `game-config/`.
3. Copie para a pasta raiz o `main.dol` exportado pelo aplicativo.
4. Copie sua imagem original de disco para a pasta raiz como `HarvestMoon.rvz`, ou use o caminho completo no comando.

O repositório e o pacote não contêm DOL, REL, ISO, RVZ ou assets do jogo.

## Etapa 1 — descoberta e pré-tradução

Execute na pasta raiz do pacote:

```sh
bash scripts/pretranslate-hmawl.sh ./main.dol
```

O script:
- verifica o SHA-1 `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374` do DOL US GYWEE9;
- executa `gcdiscover` e gera `symbols.txt`;
- usa esse mesmo mapa de símbolos no `gcbe`;
- gera `SHADER_CACHE/GYWEE9.gcbe`;
- executa `scripts/validate-gcbe.py`, que valida o cabeçalho completo de 80 bytes, versão do tradutor, flags, SHA-1, tamanho do arquivo, limites de funções/imports/relocations/código e referências internas.

As saídas `gcdiscover.log` e `gcbe.log` permanecem na pasta raiz. O DOL e o blob não são enviados ao GitHub.

## Etapa 2 — triagem headless

Com sua imagem original disponível, execute:

```sh
bash scripts/run-hmawl-headless.sh ./HarvestMoon.rvz 30
```

O teste decodifica o fluxo GX sem desenhar vídeo e sem saída de áudio. Guarde `headless.log`; ele deve indicar o primeiro bloqueio de boot, caso exista.

## Etapa 3 — launcher gráfico

Se a triagem headless avançar, tente:

```sh
bash run-hmawl.sh ./HarvestMoon.rvz
```

O launcher usa `symbols.txt` e o cache GCBE criado na etapa 1. A configuração inicial `game-config/game.cfg` não contém HLE, skips ou wrappers não comprovados.

## Como os RELs entram no runtime\n\nO backend `gc-recomp` nesta revisão inclui tradução dinâmica de módulos ligados por `OSLink`: o runtime acompanha a lista `__OSModuleInfoList`, reconstrói as seções executáveis de cada módulo carregado, traduz essas seções e registra as funções enquanto o módulo estiver ligado. O frontend gráfico e o executável headless habilitam esse mecanismo. Portanto, os três RELs não são concatenados ao DOL nem precisam de um blob estático pré-gerado: o jogo os carrega do disco e o runtime tenta traduzi-los quando forem ligados. Essa integração existe no código upstream, mas ainda precisa ser exercitada com os módulos reais de Harvest Moon durante o boot.\n\n## Auditoria dos RELs

Para reproduzir a auditoria local feita nos três módulos extraídos, copie também `HM-REL-Modules.zip` para a pasta e execute:

```sh
python3 scripts/analyze-rel.py HM-REL-Modules.zip --dol main.dol --json rel-audit.json
```

Resultado já verificado nos arquivos enviados: 32.668 registros, dos quais 32.637 são relocations efetivas; zero erros de limites de patch ou destinos DOL/REL no conjunto. Isso valida a estrutura das tabelas, não a execução de OSLink em runtime.

## Integração PortMaster do Arch R

O pacote tem um script `Harvest Moon A Wonderful Life.sh` e a pasta `HMAWL/` na organização esperada pela lista Ports. Copie o script para `/storage/roms/ports/` e HMAWL para `/storage/roms/ports/HMAWL/`. Consulte [ARCHR_PORTMASTER.md](ARCHR_PORTMASTER.md) para o fluxo de inicialização e diagnóstico. Para verificar o ambiente do console antes de tentar o jogo, execute `bash scripts/check-archr.sh`.

## Estado de validação

Confirmado:
- launcher, gcdiscover, gcbe e gc-headless-gcbe compilados como ELF64 AArch64;
- símbolos do jogo ainda precisam ser gerados localmente a partir do DOL;
- as tabelas REL foram auditadas estaticamente.

Ainda não confirmado:
- geração efetiva de `GYWEE9.gcbe` a partir do DOL enviado;
- boot do jogo no runtime;
- carregamento de wlp0/wlp1/wlp2 por OSLink;
- compatibilidade do microcódigo DSP, áudio, GX, controles, salvamento e desempenho no R36S.

A compilação das ferramentas não significa que o jogo já esteja jogável. O próximo conjunto de evidências necessário são os três logs `gcdiscover.log`, `gcbe.log` e `headless.log` gerados no ambiente ARM64 com sua cópia do jogo.
