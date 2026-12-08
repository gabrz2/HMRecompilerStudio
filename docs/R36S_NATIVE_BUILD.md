# Build e teste nativo ARM64 — Harvest Moon: A Wonderful Life

O repositório já possui um workflow que compila o launcher SDL2/GLES e as ferramentas `gcdiscover`, `gcbe` e `gc-headless-gcbe` para Linux AArch64. O artefato `hmawl-r36s-arm64-toolchain` contém esses executáveis e scripts de preparação.

## Ambiente compatível

O pacote foi compilado em Ubuntu 24.04 ARM64 (glibc), com Clang. O R36S/Arch R é o destino pretendido, mas ainda não foi testado no hardware. As bibliotecas compartilhadas precisam existir no sistema (SDL2, GLESv2/EGL, libstdc++ e dependências do SDL2). Também pode ser executado em Debian AArch64 dentro de Termux/proot; Android/Bionic puro não é o ambiente esperado para esses ELF Linux.

## Passos no R36S ou Debian AArch64

1. Baixe o artefato `hmawl-r36s-arm64-toolchain` no GitHub Actions e extraia a pasta completa.
2. Copie para a pasta o `main.dol` exportado pelo HM Recompiler Studio e sua imagem original como `HarvestMoon.rvz` (ou forneça o caminho da imagem nos comandos).
3. Confirme que o DOL é o executável US GYWEE9. O script exige SHA-1 `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`.
4. Faça descoberta e pré-tradução:

```sh
bash scripts/pretranslate-hmawl.sh ./main.dol
```

Esse comando:
- executa `gcdiscover` e escreve `symbols.txt`;
- usa o mesmo arquivo de símbolos no `gcbe`;
- gera `SHADER_CACHE/GYWEE9.gcbe`;
- confirma versão, flags e SHA-1 do DOL gravado no cabeçalho GCBE.

5. Faça a primeira triagem sem interface gráfica:

```sh
bash scripts/run-hmawl-headless.sh ./HarvestMoon.rvz 30
```

O modo headless não desenha vídeo nem reproduz áudio. Ele serve para descobrir se o runtime consegue iniciar o disco e onde o boot interrompe. Guarde `gcdiscover.log`, `gcbe.log` e `headless.log`.

6. Se a triagem avançar, tente o launcher gráfico:

```sh
bash run-hmawl.sh ./HarvestMoon.rvz
```

O launcher usa o `symbols.txt` e o cache GCBE produzidos na etapa 4. O `game.cfg` inicial não contém HLE, skips ou wrappers inventados.

## O que ainda precisa ser validado

- Inicialização do DOL GYWEE9 com o blob GCBE recém-gerado.
- Carregamento de `wlp0.rel`, `wlp1.rel` e `wlp2.rel` pelos caminhos OSLink/OSUnlink.
- Compatibilidade do microcódigo DSP/áudio usado por este título.
- Comandos GX, cópias EFB/XFB, framebuffer e apresentação no driver do R36S.
- Controles, salvamento em memory card e desempenho real.

A compilação do launcher e das ferramentas confirma a arquitetura ELF AArch64, não a compatibilidade do jogo. O primeiro log headless e, depois, o teste no aparelho são os próximos critérios de aceitação.

## Privacidade dos arquivos do jogo

O workflow de build não recebe o DOL, REL, ISO nem RVZ. A pré-tradução é executada localmente no ambiente Linux AArch64 com os arquivos que o usuário exportou. O repositório e o pacote de ferramentas não distribuem conteúdo proprietário do jogo.

## Referência estática do DOL

- Game ID: `GYWEE9`
- DOL: 3.060.224 bytes
- SHA-1: `1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374`
- Entry point: `0x80003154`
- BSS: `0x802E8E00 + 0x641A0`
- Seções text: 2.337.216 bytes, 584.304 instruções de 32 bits
- Cobertura heurística da união dos intervalos: 582.468 instruções (99,686%)

Consulte [HMAWL_BINARY_PROFILE.md](HMAWL_BINARY_PROFILE.md) para os dados de funções/jump tables e [REL_MODULE_AUDIT.md](REL_MODULE_AUDIT.md) para as validações dos três módulos.
