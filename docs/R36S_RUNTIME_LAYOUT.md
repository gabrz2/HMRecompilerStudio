# Layout de execução no R36S

Quando o launcher ARM64 estiver validado, mantenha os arquivos assim:

```text
HMAWL/
  hmawl_port                  # binário ARM64 gerado pelo build
  run-hmawl.sh                # atalho de inicialização
  game-config/
    game.cfg                 # configuração específica do jogo
  HarvestMoon.rvz             # imagem fornecida pelo próprio usuário
  SAVES/                      # criado no primeiro uso
  SHADER_CACHE/               # cache do gcbe e dos shaders Starlet
```

O repositório não contém o DOL, RELs ou imagem do jogo. Copie a sua própria ISO/RVZ para a pasta e use:

```sh
bash run-hmawl.sh
```

Também é possível passar outro caminho e opções do frontend:

```sh
bash run-hmawl.sh /caminho/HarvestMoon.iso --seconds 60
```

O script muda para o diretório do port antes de iniciar, para manter game-config/game.cfg e os caches no lugar esperado. O processo exige SDL2, OpenGL ES 3.1 e os componentes de runtime disponíveis no Arch R.

A compilação do launcher não comprova que o título inicialize, desenhe corretamente ou tenha áudio. O primeiro uso deverá traduzir o DOL e poderá levar tempo; os logs devem ser guardados para depurar qualquer erro de DSP, GX, OSLink/REL ou controles.
