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
