# Pré-tradução no computador de trabalho (sem enviar o DOL ao GitHub)

O workflow `Build host translator tools` compila somente os executáveis host `gcdiscover` e `gcbe` para Linux x86-64. Ele não recebe DOL, REL, ISO ou RVZ do usuário.

## Baixar as ferramentas host

1. Abra Actions → Build host translator tools.
2. Baixe o artefato `gc-tools-linux-x86_64`.
3. Extraia `gcdiscover` e `gcbe` para uma pasta local.
4. Use Python 3 e SHA-1 no sistema.

## Executar no DOL local

Na pasta que contém `main.dol`, `symbols.txt` e `game.cfg`:

```sh
./gcdiscover --dol ./main.dol --out ./symbols.txt
./gcbe --dol ./main.dol --symbols ./symbols.txt --config ./game.cfg --out ./GYWEE9.gcbe --progress
sha1sum ./main.dol
python3 validate-gcbe.py ./GYWEE9.gcbe --dol-sha1 1ccfd9dfb5c250c2f45c70c74cc45e5d88d22374 --flags 0
```

O arquivo GCBE produzido contém instruções AArch64, mesmo que `gcbe` esteja sendo executado em x86-64. O tradutor é uma ferramenta host que emite o código para o backend AArch64.

## Limites desta rota

- O DOL é lido localmente e não é enviado ao GitHub.
- O GCBE gerado também permanece local, a menos que o usuário decida compartilhá-lo.
- `gcdiscover` e `gcbe` traduzem código, mas não executam AArch64 no x86-64.
- O teste de boot precisa ser executado com `gc-headless-gcbe` em Linux AArch64 ou no R36S/Arch R.
- O cache só é aceito pelo runtime quando o SHA-1 e a versão do tradutor coincidem.

Essa rota permite produzir o primeiro blob real GYWEE9 aqui e, em seguida, transferir apenas `symbols.txt` e `GYWEE9.gcbe` para o dispositivo ARM64.
