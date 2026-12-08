# Auditoria dos módulos REL — GYWEE9

Base: arquivos exportados pelo HM Recompiler Studio 0.2.1. Os hashes abaixo foram conferidos com os valores de referência da análise do disco GYWEE9.

## Integridade e estrutura

| Módulo | ID | Tamanho | Seções | Código executável | Dados inicializados | BSS | SHA-1 |
|---|---:|---:|---:|---:|---:|---:|---|
| wlp0.rel | 1 | 310.164 | 22 | 192.280 | 232.068 | 16.708 | cf82697ee0d50ce11602b2b531e844f3d68c7318 |
| wlp1.rel | 2 | 433.296 | 22 | 287.060 | 311.568 | 19.188 | 509f77d903c89472be5590d45ddf65ddb2e93055 |
| wlp2.rel | 3 | 239.180 | 21 | 137.344 | 176.783 | 772 | a160e6651fd50af8471a487b9a187044f683427c |

Todos são REL versão 3. A tabela de seções, os imports e os streams de relocação cabem nos limites dos arquivos.

## Contagem correta das relocations

É importante separar registros de controle das relocations efetivas. Cada registro tem 8 bytes. Os tipos 201, 202 e 203 são, respectivamente, NOP, SECTION e END; não são patches de endereço. O NOP avança o offset para permitir saltos maiores que 0xFFFF, SECTION troca a seção do módulo atual que está sendo corrigida e END termina a lista.

| Módulo | Registros totais | Relocations efetivas | NOP | SECTION | END |
|---|---:|---:|---:|---:|---:|
| wlp0.rel | 9.727 | 9.715 | 1 | 8 | 3 |
| wlp1.rel | 15.181 | 15.170 | 0 | 8 | 3 |
| wlp2.rel | 7.760 | 7.752 | 0 | 6 | 2 |
| **Total** | **32.668** | **32.637** | **1** | **22** | **8** |

Tipos de relocation efetivos encontrados:
- ADDR32 (1): 6.184
- ADDR16_LO (4): 9.390
- ADDR16_HA (6): 9.390
- REL24 (10): 7.673

Não foram encontrados tipos efetivos fora dessas quatro famílias nos três módulos.

## Dependências entre módulos

Imports para o módulo 0 são referências ao DOL principal. Cada módulo também possui relocations para si próprio. Excluindo essas referências internas e o DOL, o grafo de dependências entre RELs é:

```text
wlp0.rel ──► wlp2.rel
wlp1.rel ──► wlp2.rel
wlp2.rel     (sem dependência de outro REL)
```

As três tabelas também contêm imports para o DOL:
- wlp0.rel: 3.176 relocations efetivas para módulo 0
- wlp1.rel: 6.300 relocations efetivas para módulo 0
- wlp2.rel: 2.733 relocations efetivas para módulo 0


## Seções BSS e compatibilidade com o tradutor dinâmico

A seção BSS é identificada no arquivo do disco por uma entrada da tabela de seções cujo offset de arquivo é zero e cujo tamanho é diferente de zero. A soma desses tamanhos é igual a `bss_size` do cabeçalho em cada módulo:

| Módulo | Seção BSS | Soma das seções BSS | BSS do cabeçalho | Resultado |
|---|---:|---:|---:|---|
| wlp0.rel | 6 | 16.708 | 16.708 | confere |
| wlp1.rel | 6 | 19.188 | 19.188 | confere |
| wlp2.rel | 6 | 772 | 772 | confere |

O byte `0x33` do cabeçalho bruto está zerado nos três arquivos. Esse byte representa o índice da seção BSS na estrutura de módulo carregada; o loader do GameCube o preenche durante `OSLink`. Portanto, não devemos interpretar o zero no cabeçalho de disco como “BSS ausente”. A fonte confiável para validar o tamanho BSS antes da carga é a tabela de seções com offset zero mais o `bss_size`.

### Compatibilidade com o caminho de tradução de REL do gc-recomp

O runtime de gc-recomp recebe o módulo já carregado na memória do jogo, lê suas seções e monta uma imagem DOL temporária para o tradutor. Esse conversor aceita até 7 seções executáveis e 11 seções de dados inicializados, enquanto entrega o BSS separadamente.

Os três RELs de GYWEE9 apresentam a mesma geometria:
- 1 seção executável;
- 4 seções de dados inicializados;
- 1 seção BSS.

Assim, os três módulos ficam abaixo dos limites estruturais desse conversor. Isso é uma boa evidência de que a quantidade de seções não impede a tradução dinâmica, mas **não comprova** que `OSLink`, as relocações já aplicadas, a descoberta de funções ou a execução recompilada funcionarão neste jogo. A confirmação depende do primeiro boot com logs do runtime.

## Validação realizada

O parser verificou:
1. Cabeçalhos REL, versão e limites da tabela de seções.
2. Alinhamento e limites da tabela de imports.
3. Presença de SECTION antes de patches e de END em cada stream.
4. Limites dos offsets de patch dentro das seções de origem.
5. Índices/addends das seções de módulos REL fornecidos.
6. Endereços de destino de imports do módulo 0 contra as seções e BSS do main.dol.

Resultado com o main.dol enviado:
- 3 módulos analisados.
- 8 import streams individuais (3 em wlp0.rel, 3 em wlp1.rel e 2 em wlp2.rel).
- 32.668 registros de relocação lidos.
- 32.637 relocations efetivas.
- **0 erros de estrutura, patch fora de seção ou destino não resolvido no conjunto fornecido.**

Essa validação confirma consistência estrutural das tabelas; não executa OSLink, não prova que todos os módulos carreguem corretamente em runtime e não substitui a tradução dinâmica de RELs pelo gc-recomp/Starlet.
