# Diagnóstico do renderizador GX — Harvest Moon: A Wonderful Life

Data da atualização: 2026-12-11

## Sintoma observado

Nas capturas anteriores, cenário 3D e personagens eram renderizados, mas o texto/HUD aparecia como barras verticais. Isso confirma uma falha visual na interface, mas não identifica isoladamente sua causa. As hipóteses continuam incluindo formato/ordem da textura ou TLUT, coordenadas UV/dimensões/tiling, estado TEV, blending/alpha e geometria de linhas/pontos.

O bloqueio de matrizes em draws de linha/ponto no Starlet era real, porém ainda não foi demonstrado que ele é a causa direta das barras do HUD.

## Dependência fixada

- Repositório: `Producdevity/starlet`
- Commit: `6061a292ed447f3600f484cc077e8d9f5d88e0ee`
- Arquivos analisados: `src/gx/gles/direct.cpp`, `src/gx/line_point.cpp`,
  `src/gx/texture.cpp`, `src/gx/vertex_stream.cpp`,
  `include/starlet/gx/vertex_stream.hpp` e
  `include/starlet/gx/line_point.hpp`.

## Alteração implementada na branch

O patch `scripts/patch-starlet-linepoint-uniform-matrices.py` agora:

- transforma cada posição de linha/ponto usando o PN efetivo do próprio registro;
- preserva os três words PN/TEX na geometria batched;
- usa a tabela completa de matrizes XF para os TEX indices variáveis lidos pelo shader;
- calcula offsets de pixel de linha/ponto por texgen e por linha de matriz TEX, escolhendo a linha correta para cada vértice durante a expansão;
- rejeita linhas de matriz inválidas, offsets não finitos e combinações não suportadas, em vez de continuar com geometria incorreta.

O caminho de matrizes uniformes continua disponível. O suporte expandido é limitado às primitivas de linha/ponto; draws triangulares com índices explícitos continuam fora deste caminho batched.

## Verificações adicionadas

A workflow ARM64 executa, antes da compilação principal:

1. aplicação do patch aos fontes Starlet pinados;
2. verificação estrutural do contrato de fonte;
3. testes de idempotência e falha segura do aplicador;
4. compilação e execução de um teste C++ contra o próprio `line_point.cpp`, com dois vértices que usam linhas TEX diferentes, verificação dos offsets S/T e rejeição de dados não finitos.

Esse teste comportamental valida a expansão de linhas/pontos; ainda não valida o PN transform no pipeline GLES completo, a decodificação de texturas/TLUT, TEV nem pixels do jogo.

## Resultado da CI e critério para a beta

A execução ARM64 da branch no GitHub Actions (run `48856090604`, job `150234133514`) concluiu com sucesso todas as etapas: patch Starlet, verificações estruturais e comportamentais, compilação dos executáveis AArch64, smoke test sintético, empacotamento PortMaster e validação de metadados/dependências. Isso confirma a construção do pacote e os testes automatizados descritos acima, não a renderização correta do jogo.

Ainda faltam uma execução headless do jogo original com comparação de framebuffer e o teste no R36S RK3326 físico. A validação de hardware deverá cobrir HUD legível, controles, áudio, taxa de quadros, carregamento de RELs e estabilidade.

O pacote não inclui ISO/RVZ, DOL, REL nem assets do jogo. A alteração não deve ser tratada como beta jogável enquanto esses critérios não forem cumpridos.

## Rastreamento do planejamento de textura e TEV (2026-12-12)

Foi inspecionado o código upstream no commit fixado, incluindo
`src/gx/gles/direct.cpp`, `src/gx/direct.cpp`,
`src/gx/texture.cpp` e `include/starlet/gx/texture.hpp`.

### Separação de estado confirmada

O caminho `grouped_state` monta grupos distintos:

- Raster: registradores de rasterização e estado EFB.
- Texturas: máscara de mapas do programa, associação de cada estágio TEV
  amostrador ao par mapa/coordenada, lookups indiretos, escalas BP de
  coordenadas, registradores BP de textura dos mapas ativos e dimensões
  efetivas de cada textura.
- TEV: uniforms TEV capturados separadamente.

O planejamento de textura chama `plan_direct_textures`, que descreve cada
mapa ativo com `describe_texture`, valida sampler/LOD e calcula escala de
coordenadas e tamanho de imagem para cada estágio amostrador. O estado TLUT
não é simplesmente presumido estático: o renderer calcula uma geração para
a faixa de paleta correspondente e invalida a reutilização quando ela muda.

### Consequência para o diagnóstico

A inspeção confirma que há duas camadas distintas a observar:

1. Associação/escala: estágio TEV -> mapa -> coordenada, escalas BP e
   dimensões usadas para normalizar UV.
2. Conteúdo: formato GX, dimensões, endereço, sampler, TLUT e bytes de origem
   usados na captura e decodificação da textura.

O caminho de paleta acelerado por cópia residente encontrado em
`palette_lookup` só cobre CI4 e CI8; CI14x2 não usa esse atalho específico.
Isso não demonstra que o HUD use qualquer desses formatos, nem que a TLUT
seja a causa das barras.

### Limitação que permanece

O fonte permite identificar os campos disponíveis, mas não revela quais
valores o jogo efetivamente emite durante a tela problemática. Sem uma
execução instrumentada do jogo e sem capturas de referência do framebuffer,
não é possível atribuir a falha a um mapa, formato, escala UV, TLUT ou estágio
TEV específico. Não foi feita alteração funcional no renderer nesta etapa.

## Diagnóstico de draws GX (12/12/2026)

A branch agora pode emitir linhas de metadados dos draws com
`STARLET_GX_DRAW_DIAGNOSTICS=1..256`. Sem essa variável, o caminho não gera
saída. O limite absoluto é 256 draws; a coleta examina no máximo 512 pares UV
por coordenada e escreve em stderr.

Cada linha registra primitive e contagem de vértices, rotas TEV estágio→mapa/
coordenada e operações/entradas dos combinadores, teste alpha e Z-texture, fonte
e escala UV, intervalo UV agregado, descritor da textura, sampler, configuração
TLUT e geração da paleta. Nenhum texel, byte de origem, shader ou conteúdo da
paleta é impresso.

A CI compila e executa testes de serialização/capacidade, amostragem UV,
validação do patch e contrato de fonte contra o Starlet pinado. Isso valida a
instrumentação, não identifica a causa das barras. Ainda é necessária uma
execução do jogo original com esses logs e uma comparação de framebuffer para
atribuir a falha visual.

## Coleta local de draws e framebuffer no R36S

O pacote agora inclui `scripts/capture-hmawl-gx-diagnostics.sh`. Com a imagem
original e a pré-tradução já instaladas no dispositivo, execute a partir de
`hmawl/`:

```sh
bash scripts/capture-hmawl-gx-diagnostics.sh ./HarvestMoon.rvz 30 ./gx-run 120
```

O script exige `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe`, ativa
`STARLET_GX_DRAW_DIAGNOSTICS=256`, registra metadados sem conteúdo de
texturas, limita a sessão a 60 segundos e captura um quadro a cada 120–1200
fields. O resultado fica local em `gx-run/runtime.log` e
`gx-run/frames/*.ppm`; a imagem do jogo e os quadros não são enviados. As
capturas podem ser comparadas a uma referência com a mesma tela e resolução,
enquanto o log relaciona draws às informações de UV, textura, TLUT e TEV.
Essa coleta ainda precisa ser executada no dispositivo e comparada com uma
referência para identificar a causa das barras.
