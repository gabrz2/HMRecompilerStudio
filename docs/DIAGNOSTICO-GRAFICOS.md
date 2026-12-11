# Diagnóstico do renderizador GX — Harvest Moon: A Wonderful Life

Data: 2026-12-10

## Estado observado

As capturas enviadas mostram o cenário 3D e os personagens renderizados. A região de texto/HUD, porém, aparece como blocos de barras verticais. Isso confirma um defeito de renderização da interface, mas **não identifica sozinho** se a causa é textura, coordenadas UV, paleta, estado TEV ou geometria de linhas/pontos. Não há log de erro do R36S anexado às capturas.

## Dependências inspecionadas

O frontend usa Starlet como renderer GX. O submódulo fixado no projeto é:

- Repositório: `Producdevity/starlet`
- Commit: `6061a292ed447f3600f484cc077e8d9f5d88e0ee`

Arquivos inspecionados nesse commit:

- `src/gx/gles/direct.cpp`
- `src/gx/line_point.cpp`
- `src/gx/texture.cpp`
- `src/gx/vertex_stream.cpp`
- `include/starlet/gx/vertex_stream.hpp`
- `include/starlet/gx/line_point.hpp`

## Bloqueio confirmado no código: linhas/pontos com índices de matriz por vértice

Em `GlesDirect::Impl::draw_batched`, o renderer retorna `false` quando `StreamFormat::matrices` está ativo. Para primitivas GX de linha e ponto, `draw()` exige que `draw_batched` seja concluído; caso contrário, lança:

`GX lines and points need a fast unlit program without per-vertex matrices`

O fluxo de conversão em `vertex_stream.cpp` guarda os índices efetivos PN/TEX em três palavras de 32 bits no fim de cada registro quando o layout contém índices explícitos. Portanto, uma correção precisa respeitar os índices de matriz de cada vértice, não apenas substituir o teste por uma permissão incondicional.

O caminho atual de linhas/pontos transforma os vértices para eye space com uma única matriz PN e depois chama `expand_lines_points`. Uma implementação segura precisa selecionar a matriz PN de cada registro, transformar a posição antes da expansão, e verificar também se algum texgen ativo consome índices explícitos por vértice. Não foi alterado o renderer nesta etapa porque ignorar os índices ou apenas remover `format.matrices` causaria geometria incorreta.

**Importante:** esse limite de código é real, mas ainda não há evidência de que ele seja a causa direta das barras no HUD das capturas.

## Texturas e interface

O decodificador `src/gx/texture.cpp` contém caminhos para I4, I8, IA4, IA8, RGB565, RGB5A3, RGBA8, CI4, CI8, CI14x2 e CMPR. Assim, não é correto concluir apenas pela aparência que “falta suporte a textura de fonte”.

As barras no HUD podem decorrer de:
- formato/ordem dos dados da textura de fonte ou TLUT;
- coordenadas de textura ou dimensões/tiling da imagem;
- estado TEV, blending ou alpha;
- geometria de linhas/pontos usada pelo HUD.

A causa só pode ser isolada correlacionando o draw do HUD com os descritores de textura, paleta, UVs e estado TEV. O renderer já possui pontos de observação para estatísticas, mas ainda não foi adicionado tracing específico nem validado um patch.

## Próximas alterações técnicas

1. Criar um teste unitário isolado para expandir linhas e pontos com índices PN explícitos e matrizes diferentes por vértice.
2. Implementar o caminho CPU de transformação por vértice sem alterar a semântica de texgens.
3. Adicionar tracing opt-in e limitado para draws pequenos do HUD: primitiva, formato GX, dimensões, mapa de textura, formato de paleta, hash da textura e estado de coordenadas/TEV. Não registrar dumps de conteúdo do jogo.
4. Reproduzir o caso em QEMU/headless e comparar o framebuffer antes/depois.
5. Rodar a build AArch64 e os testes do projeto.
6. Só marcar a beta como jogável depois de validar inicialização, HUD legível, controles, áudio e estabilidade no R36S físico.

## Limites desta análise

- Nenhum código do Starlet foi modificado nesta etapa.
- Nenhum novo binário foi compilado nesta etapa.
- As capturas não comprovam áudio, controles, taxa de quadros ou estabilidade.
- A validação física no R36S continua pendente.


## Detalhe confirmado: formato dos índices de matriz por vértice

A leitura completa de `vertex_stream.cpp` confirmou a disposição exata:

- O registro acrescenta três palavras de 32 bits no fim, após posição, normal, cores e coordenadas de textura.
- Os índices efetivos PN/TEX0..TEX7 ocupam um byte cada, empacotados em ordem de índice nas três palavras.
- O byte alto da primeira palavra é substituído pelo índice de linha normal calculado por `transform_normal_row(PN)`; os seis bits baixos do primeiro byte continuam identificando PN.
- Para índices não explícitos, os valores são preenchidos a partir dos latches do estado GX.
- O fluxo de linha/ponto usa `append_stream_records`, que já produz esses registros completos; portanto, os dados necessários para escolher PN por vértice existem antes da expansão.

Isso delimita uma possível correção, mas também mostra por que não basta remover `|| format.matrices`:
1. A posição precisa ser transformada pela matriz PN identificada em cada registro.
2. Índices TEX explícitos precisam ser iguais aos latches atuais ou ter seu efeito aplicado por vértice; caso contrário, o caminho batched altera o mapeamento de textura.
3. Índices PN fora do intervalo válido precisam ser rejeitados sem ler fora de `xf_data`.
4. O formato intermediário batched precisa deixar de declarar/esperar o bloco de índices de matriz depois de transformar as posições.

A correção ainda não foi aplicada. Preferi não escrever uma alteração especulativa em um renderer de terceiros sem primeiro ter um teste que compare a transformação por vértice com a transformação GX de referência.

## Etapa de compilação

O workflow `.github/workflows/r36s-native-build.yml` compila o frontend AArch64 contra gc-recomp e Starlet pinados, executa smoke tests com DOL sintético e empacota o PortMaster. Esses testes verificam toolchain, tradução sintética e estrutura do pacote; **não** reproduzem o HUD de Harvest Moon e não validam a execução física no RK3326.


## Atualização de CI — Build #98 (2026-12-11)

A execução `48697358831` concluiu com sucesso no GitHub Actions. O log confirma:

- Aplicação do script `patch-starlet-linepoint-uniform-matrices.py` ao Starlet pinado.
- Todas as verificações de `check-starlet-linepoint-contract.py` aprovadas.
- Compilação do frontend e ferramentas AArch64 concluída.
- Smoke test de `gcdiscover` e `gcbe` com DOL sintético aprovado.
- Empacotamento Arch R PortMaster, validação de scripts/metadados/XML e dependências dinâmicas AArch64 concluídos.
- Artefato `hmawl-r36s-archr-portmaster` publicado (2.092.204 bytes).

Execução: https://github.com/gabrz2/HMRecompilerStudio/actions/runs/48697358831

### O que esse resultado não prova

O smoke test usa um DOL sintético e não executa os draws do HUD de Harvest Moon. O teste de contrato verifica a forma do código-fonte, não a equivalência visual do renderer. Portanto, Build #98 prova que o patch compila e o pacote é montado, mas não prova que o HUD foi corrigido nem que o jogo está jogável.

### Validação ainda necessária para a beta

- Teste comportamental de linhas/pontos com matrizes explícitas uniformes e variáveis.
- Execução headless com a imagem original do jogo e comparação de framebuffer.
- Validação no RK3326 físico de HUD, controles, áudio, taxa de quadros, carregamento de RELs e estabilidade.

Não classificar o artefato Build #98 como beta jogável até esses critérios serem atendidos.


## Instrumentação opt-in de linhas/pontos GX

A investigação recebeu um diagnóstico limitado para identificar quando um draw de linha/ponto chega ao caminho expandido com índices PN/TEX diferentes dos latches atuais.

- Ativação: definir `HMAWL_GX_LINEPOINT_TRACE=1` no ambiente do processo.
- Saída: linhas `[HMAWL-GX-LP] matrix-mismatch` com primitiva, índice do vértice e os três words efetivos/esperados.
- Limite: no máximo 32 registros por processo.
- Privacidade/volume: não grava vértices, texturas, paletas nem conteúdo da imagem do jogo.
- Com a variável ausente, não há saída adicional e o comportamento do renderer permanece igual.

Esse diagnóstico não corrige índices variáveis. Ele serve para determinar se o HUD está batendo no bloqueio de matrizes por vértice ou se precisamos priorizar outra hipótese (textura/TLUT, UV ou TEV). A mensagem de erro genérica permanece quando a validação falha.

O patch foi adicionado à branch de análise e precisa passar pela CI AArch64. Ainda não existe uma captura real do HUD correlacionada com esses registros.
