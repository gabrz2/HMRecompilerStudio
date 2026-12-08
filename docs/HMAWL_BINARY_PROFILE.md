# Perfil estático inicial — Harvest Moon: A Wonderful Life (GameCube US)

Este perfil foi calculado a partir dos arquivos de análise fornecidos para a imagem identificada como GYWEE9. Ele é um inventário estático; não substitui o gcdiscover do gc-recomp nem comprova execução.

## Identidade e integridade

- Game ID: GYWEE9
- Título: Harvest Moon: A Wonderful Life
- main.dol: 3.060.224 bytes
- SHA-1 do main.dol: 1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374
- Entry point: 0x80003154
- BSS: 0x802E8E00, tamanho 0x641A0

O SHA-1 confere com o DOL extraído da imagem RVZ de desenvolvimento.

## Organização do DOL

| Região | Seções | Bytes |
|---|---:|---:|
| Text (código) | 2 | 2.337.216 |
| Data | 8 | 722.752 |
| Total de seções text/data | 10 | 3.059.968 |

O cabeçalho DOL ocupa os primeiros 0x100 bytes do arquivo.

## Instruções PowerPC no text

Foram percorridas 584.304 palavras de 32 bits das seções text.

| Instrução / classe | Ocorrências |
|---|---:|
| bl | 38.884 |
| b | 18.757 |
| blr | 12.543 |
| bctr | 248 |
| bctrl | 2.256 |
| Primário op 4 (paired-single) | 2.777 |
| Primário op 59 | 6.993 |
| Primário op 63 | 7.137 |
| Load/store primários op 48–55 | 27.273 |
| PSQ aproximado (op 56, 57, 60, 61) | 3.460 |

As contagens op 59/63 incluem a família de instruções de ponto flutuante; o decoder de destino deve distinguir sub-opcodes e semântica Gekko.

## Descoberta de funções dos arquivos fornecidos

Os CSVs apresentam duas etapas distintas:

- functions.csv: 15.878 pontos candidatos, antes da consolidação em intervalos de função.
- functions_cfg.csv: 12.718 intervalos, todos com endereço inicial único.

Distribuição no functions_cfg.csv:

| Origem | Intervalos |
|---|---:|
| forte | 9.898 |
| ponteiro | 2.473 |
| lacuna | 347 |
| Total | 12.718 |

A união dos intervalos cobre 2.329.872 dos 2.337.216 bytes text, ou 99,686% (582.468 de 584.304 instruções de 32 bits). A soma das contagens por linha é 587.705 instruções, maior do que a união porque há sobreposição entre intervalos; não somar os tamanhos das linhas como código único.

Observações de qualidade:
- 2.996 intervalos têm entre 1 e 3 instruções.
- 32 intervalos têm mais de 1.000 instruções.
- 1 intervalo tem zero instruções.
- 27 linhas têm a flag palavra_zero.
- 1 linha tem a flag bctr_nao_resolvido.

A lista fornecida é uma análise heurística inicial. Os símbolos definitivos para a tradução devem ser gerados e validados pelo gcdiscover do gc-recomp.

## Jump tables e indireções

- 247 jump tables registradas em jumptables.csv.
- 6.457 entradas somadas nas tabelas.
- 14 tabelas têm mais de 64 entradas.
- Maior tabela: 291 entradas, em 0x8029B910, associada ao bctr em 0x80024EF0.
- bctr_pendentes.txt registra 1 indireção ainda não resolvida, no endereço 0x80235DA0 dentro da função 0x80235D7C; as instruções anteriores carregam CTR com r12 antes do bctr.

A resolução de jump tables é crítica para não perder blocos de switch e fluxo indireto na tradução.

## Módulos REL identificados na imagem

| Módulo | Tamanho | SHA-1 |
|---|---:|---|
| wlp0.rel | 310.164 bytes | cf82697ee0d50ce11602b2b531e844f3d68c7318 |
| wlp1.rel | 433.296 bytes | 509f77d903c89472be5590d45ddf65ddb2e93055 |
| wlp2.rel | 239.180 bytes | a160e6651fd50af8471a487b9a187044f683427c |

Esses módulos precisam ser verificados no runtime após OSLink. A extração dos arquivos não equivale a tradução ou execução dos RELs.

## Resultado da primeira tradução real

O gcdiscover upstream descobriu 12.087 funções (243 jump tables, 2 indireções não resolvidas). O gcbe emitiu 12.157 funções e 20.203.760 bytes AArch64, processou 582.916 instruções, reportou 5.148 valores spill, 66 spin loops e zero instruções inválidas. O blob `GYWEE9.gcbe` tem 20.637.936 bytes e SHA-256 `6b73fc7130d8692fd3d3b3cc346b76e30d2e1694b6bba4ebc91a3163631bd049`. Essa é a primeira tradução binária real do DOL; não é ainda um teste de boot.

## Próximas verificações

1. Comparar a descoberta heurística acima com a saída do gcdiscover upstream.
2. Rodar gcbe e guardar as métricas de funções, instruções inválidas, valores spill e tempo de tradução.
3. Iniciar headless e registrar o primeiro ponto de falha, caso exista.
4. Confirmar hash/protocolo do DSP microcode carregado pelo título.
5. Confirmar chamadas OSLink/OSUnlink e tradução dos três RELs.
6. Depois do boot estável, testar o frontend GLES, controle e desempenho no hardware R36S.
