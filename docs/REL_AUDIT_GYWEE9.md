# Auditoria dos módulos REL — Harvest Moon: A Wonderful Life (GYWEE9)

Esta auditoria foi executada localmente sobre os arquivos fornecidos pelo usuário em 8 de dezembro de 2026. Os arquivos proprietários do jogo não foram enviados ao repositório.

## Integridade

| Arquivo | Tamanho | SHA-1 |
|---|---:|---|
| wlp0.rel | 310.164 bytes | `cf82697ee0d50ce11602b2b531e844f3d68c7318` |
| wlp1.rel | 433.296 bytes | `509f77d903c89472be5590d45ddf65ddb2e93055` |
| wlp2.rel | 239.180 bytes | `a160e6651fd50af8471a487b9a187044f683427c` |

Os três módulos são REL versão 3 e os IDs encontrados são 1, 2 e 3, respectivamente.

## Seções e relocações

| Módulo | Seções | Bytes executáveis | Bytes inicializados | BSS | Registros | Relocações efetivas |
|---|---:|---:|---:|---:|---:|---:|
| wlp0.rel | 22 | 192.280 | 232.068 | 16.708 | 9.727 | 9.715 |
| wlp1.rel | 22 | 287.060 | 311.568 | 19.188 | 15.181 | 15.170 |
| wlp2.rel | 21 | 137.344 | 176.783 | 772 | 7.760 | 7.752 |
| **Total** | — | **616.684** | **720.419** | **36.668** | **32.668** | **32.637** |

Os 31 registros restantes são marcadores de controle (NOP, SECTION e END), não patches de relocação.

## Dependências importadas

- `wlp0.rel` importa os módulos 0 (DOL principal), 1 (si próprio) e 3 (`wlp2.rel`).
- `wlp1.rel` importa os módulos 0 (DOL principal), 2 (si próprio) e 3 (`wlp2.rel`).
- `wlp2.rel` importa os módulos 0 (DOL principal) e 3 (si próprio).

A relação entre módulos externos encontrada é, portanto:

```text
DOL principal (módulo 0)
  ├── wlp0.rel (módulo 1) ──┐
  ├── wlp1.rel (módulo 2) ──┼── importa wlp2.rel (módulo 3)
  └── wlp2.rel (módulo 3) ──┘
```

A auditoria verificou 32.637 relocações efetivas e não encontrou erros de limites de patch ou destinos DOL/REL no conjunto analisado.

## Limite da conclusão

Isto confirma a estrutura dos arquivos, os hashes, as tabelas de seções, as importações e os registros de relocação. Não prova que o runtime executou `OSLink` corretamente nem que as rotinas recompiladas dos módulos funcionam. A integração de runtime precisa ser testada durante o boot do jogo.
