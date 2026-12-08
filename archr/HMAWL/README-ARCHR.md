# Instalação manual no Arch R

O pacote extraído segue a organização esperada pela lista Ports do Arch R.

Copie os dois itens do pacote para a pasta de ports da partição ROMs:

- `Harvest Moon A Wonderful Life.sh` para `/storage/roms/ports/`
- a pasta `HMAWL/` para `/storage/roms/ports/HMAWL/`

Depois copie seus arquivos próprios:

- `main.dol` exportado pelo HM Recompiler Studio 0.2.1 para `HMAWL/main.dol`
- sua imagem original GameCube RVZ para `HMAWL/HarvestMoon.rvz`

Abra **Ports → Harvest Moon: A Wonderful Life**. O script carrega `control.txt` e `mod_ArchR.txt`, executa `get_controls`, seleciona Wayland/PulseAudio e chama `pm_platform_helper`. Se ainda não houver símbolos/cache, a primeira inicialização tenta executar `gcdiscover` e `gcbe` localmente.

O pacote não contém o DOL, RELs, ISO/RVZ, saves ou assets do jogo. A primeira tradução pode demorar e o jogo ainda é experimental; mantenha `gcdiscover.log`, `gcbe.log` e `/var/log/exec.log` para diagnóstico.
