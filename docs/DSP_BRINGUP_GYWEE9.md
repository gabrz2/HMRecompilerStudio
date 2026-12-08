# DSP bring-up — GYWEE9

## Dados observados

A execução headless de Harvest Moon: A Wonderful Life identificou:

- Código de init DSP: FNV-1a `0xD3D8D1AD` sobre os primeiros 128 bytes em `0x01000000`.
- Esse hash não corresponde ao único init code reconhecido diretamente pelo runtime (hash `0x0F13C74C`).
- O runtime usa o fallback do boot ROM, enviando `0x8071FEED`.
- O jogo envia a sequência de mails de upload do microcódigo.
- Microcódigo carregado: hash `0x64BC6168`, 6.624 bytes, endereço físico `0x002E3DA0`, entry `0x0010`.
- O hash `0x64BC6168` é early AX/MusyX, já coberto por Starlet em `src/dsp/ax.cpp`.
- A sessão de gravação `GCRT_DSP_RECORD` conteve 3.058 mails CPU→DSP, 1.019 mails DSP→CPU, 2.927 escritas de controle, 870 blocos ARAM e um evento de upload de microcódigo.

O aviso de init code não modelado é, portanto, **não fatal neste boot**: o fallback de boot ROM foi seguido pelo carregamento do modelo early AX. Não se deve simplesmente adicionar `0xD3D8D1AD` à lista de hashes reconhecidos e enviar o greeting alternativo sem antes comparar o comportamento do código.

## Fluxo de áudio observado

A gravação WAV do build 49 foi estéreo PCM 16-bit, 32 kHz, com 893.760 frames (27,93 segundos armazenados). Os primeiros 20 segundos permaneceram silenciosos e as amostras tornaram-se não-zero no trecho final; 11,79% das amostras foram não-zero, com RMS global aproximado de 702 em escala PCM int16. Isso prova que o caminho AI produziu dados, mas não que a música e os efeitos estejam corretos.

A fidelidade do modelo early AX pode ser investigada com o recorder e o Dolphin DSP LLE, conforme a infraestrutura upstream. A documentação Starlet informa que o microcódigo early AX `0x64BC6168` é o mesmo perfil testado com Mario Party 4 e possui um modelo host em `src/dsp/ax.cpp`: https://github.com/Producdevity/starlet/blob/master/docs/DSP-microcode.md.

## Próximas verificações

1. Comparar a sequência de mails, interrupções, DMA e áudio de GYWEE9 com Dolphin DSP LLE.
2. Confirmar se o código de init `0xD3D8D1AD` precisa de uma emulação própria ou se o fallback atual é semanticamente suficiente.
3. Ouvir a captura de áudio no R36S real e verificar música, efeitos, sincronização e ausência de estalos.
4. Não modificar o hash de init reconhecido até existir comparação comportamental.
