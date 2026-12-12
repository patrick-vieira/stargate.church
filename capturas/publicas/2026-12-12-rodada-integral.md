# STAR-119 — preservação da rodada pública integral

A rodada `2026-12-12T18-33-38.756Z-a6e6c7` está **somente local**, em `_provas/STAR-119/` na cadeira e1. Não há endereço remoto confirmado nem preservação durável concluída. O arquivo `.tar.gz` ao lado da rodada contém a pasta completa, incluindo `index.html`, `manifest.json`, imagens e vídeos, e foi comparado com ela por `tar -dzf`.

- Pacote: `2026-12-12T18-33-38.756Z-a6e6c7.tar.gz`, 81.081.117 bytes; SHA-256 `d4049334a310e367b88f6e7c99c9ea22b35ab1455f0ec86b1b291504344d6ee5`.
- Manifesto interno: SHA-256 `03dc564d8a09ff09b88b77ef3eeeb02da3ca1bd3848f1c167d84a4fc51ac483d`.
- Índice interno: SHA-256 `eae91cd64315f86c33d78b9fc54c2bcf37c0063f0d0249193053b20e733b8cd3`.
- São 34 páginas capturadas em dois viewports e 68 vídeos, mais dois aliases HTTP 301 que a versão anterior registrou como falhas. O manifesto identifica o capturador usado; seu SHA local não comprova a versão do servidor. Recursos bloqueados e falhos constam no manifesto. A amostra versionada separadamente não substitui esta rodada.

## Entrega ao armazenamento

1. O responsável pelo ImageTools deve confirmar acesso próprio, aceitação e recuperação de arquivo `.tar.gz` integral, limites e política de acesso. O cliente existente em `core/servicos/imagetools.py` é específico de áudio/vídeo; não comprova suporte a arquivos compactados nem recuperação de catálogo. Não alterar a extensão ou o tipo do pacote para contornar essa limitação.
2. Enviar o pacote pelo fluxo existente, após a confirmação; registrar identificador estável, local recuperável e política de acesso sem registrar credenciais ou URLs temporárias. Se esse fluxo não aceitar o pacote, solicitar ao responsável um procedimento compatível no próprio ImageTools.
3. Recuperar o arquivo por esse identificador e verificar o SHA-256 acima antes de descompactar. Abrir o `index.html` extraído e executar `node scripts/captura/verificar.mjs CAMINHO/manifest.json`; as quatro falhas históricas dos aliases já descritas continuam registradas. Conferir também o hash do manifesto. Só então registrar a localização e a verificação como preservação remota concluída.

Não enviar catálogos privados para este fluxo público. O pacote local não é versionado pelo Git e pode desaparecer com a cadeira.
