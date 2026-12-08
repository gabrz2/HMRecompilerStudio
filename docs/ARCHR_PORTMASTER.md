# Integração específica com Arch R — R36S

Este port agora é empacotado no formato de ports do Arch R/PortMaster, em vez de ser apenas um binário para iniciar por SSH.

## Perfil oficial da plataforma considerado

A documentação de ports do Arch R descreve o RK3326 como AArch64, userland Arch Linux ARM/glibc 2.40, 1 GB de RAM, compositor sway/Wayland e áudio PipeWire com PulseAudio compatibility. A resolução do R36S é 640×480.

A renderização deste launcher usa SDL2 + OpenGL ES 3.1. O Arch R documenta GLES 3.x no libmali e até GLES 3.1 no Mesa/Panfrost. Portanto, o frontend não exige OpenGL desktop nem Vulkan e, pela API gráfica escolhida, não deve exigir troca obrigatória para Panfrost. Isso ainda precisa ser verificado no aparelho.

## Integração PortMaster

O pacote contém:
- `Harvest Moon A Wonderful Life.sh` na raiz do pacote, com a assinatura `# PORTMASTER:`.
- `HMAWL/port.json` com arquitetura `aarch64`.
- binários `hmawl_port`, `gcdiscover`, `gcbe` e `gc-headless-gcbe`.
- scripts, configuração e documentação na pasta HMAWL.

O script de entrada:
1. localiza e carrega `control.txt`;
2. carrega `mod_ArchR.txt` quando disponível;
3. chama `get_controls` para gerar `SDL_GAMECONTROLLERCONFIG_FILE` e preparar as bibliotecas de compatibilidade;
4. usa Wayland e PulseAudio (PipeWire) para SDL e define `SDL_APP_ID=hmawl_port` para coincidir com o identificador passado a `pm_platform_helper`;
5. chama `pm_platform_helper` para colocar a janela `hmawl_port` em tela cheia no sway;
6. pré-traduz o DOL local se o cache ainda não existir;
7. executa o jogo e chama `pm_finish` ao sair.

A metadata não declara `opengl` em `attr.reqs`, pois o port usa GLES, não OpenGL desktop. O launcher pede contexto ES 3.1, dentro do limite documentado para Panfrost; libmali oferece GLES 3.x.

## Instalação

Extraia o artefato `hmawl-r36s-archr-portmaster` e copie:
- o script `Harvest Moon A Wonderful Life.sh` para `/storage/roms/ports/`;
- a pasta `HMAWL/` para `/storage/roms/ports/HMAWL/`.

Na pasta `HMAWL/`, adicione os arquivos próprios:
- `main.dol` exportado do aplicativo;
- `HarvestMoon.rvz` (sua imagem original do jogo).

Abra **Ports → Harvest Moon: A Wonderful Life**. A primeira inicialização gera `symbols.txt` e `SHADER_CACHE/GYWEE9.gcbe` localmente; essa tradução pode demorar.

## Diagnóstico no console

Para coletar o ambiente antes/depois do primeiro teste, execute na pasta HMAWL:

```sh
bash scripts/check-archr.sh
```

Isso cria `archr-diagnostic.txt` sem incluir a imagem de jogo. Depois de iniciar pela lista Ports, confira:
- `/var/log/exec.log`: saída do script e runtime;
- `HMAWL/gcdiscover.log`: descoberta de funções;
- `HMAWL/gcbe.log`: tradução PowerPC → GCBE;
- `HMAWL/headless.log`: somente se a triagem headless for executada manualmente.

Teste também `ldd HMAWL/hmawl_port` no próprio R36S e procure dependências com `not found`. Não copie `libEGL`, `libGLES`, `libgbm` ou bibliotecas de driver para o port: o Arch R precisa usar as bibliotecas correspondentes ao driver ativo.

**Status:** o pacote e o launcher foram compilados para AArch64, mas a compatibilidade do runtime com a imagem Arch R específica, o boot do jogo, DSP, GX, OSLink/REL, áudio e controles ainda não foram testados no R36S.
