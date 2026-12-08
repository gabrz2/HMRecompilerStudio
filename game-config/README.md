# Configuração específica do jogo

Ainda não há diretivas HLE, wrappers ou skips confirmados para Harvest Moon: A Wonderful Life.

Começar com um arquivo `game.cfg` vazio e executar primeiro sem substituições. Só adicionar diretivas depois de identificar o endereço e validar a semântica da função. O formato upstream aceita `hle`, `wrap`, `save_context`, `function`, `exact` e `skip`; detalhes em `gc-recomp/recompiler/image.hpp`.

Não copiar endereços de outros jogos GameCube.
