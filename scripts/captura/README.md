# STAR-119 — captura para direção criativa

O capturador automático, sem IA ou cliques, parte da home e do sitemap, percorre links internos deduplicados e escreve uma pasta inédita por rodada com `index.html` imprimível, `manifest.json`, imagens e vídeos. Cada página é visitada em 1920×1080 e 390×844. O manifesto informa horário UTC, HTTP, viewports, falhas, SHA informado (ou do checkout, sem afirmar que seja o código em produção), dimensões, hashes e bytes. O vídeo percorre a página automaticamente durante a duração pedida; o PNG registra a página inteira.

## Preparar e executar

Requer Node.js 22.12 ou posterior, npm, Chromium e ffmpeg/ffprobe. Instale a dependência fixada com `npm ci --prefix scripts/captura`. Chromium padrão `/usr/bin/google-chrome`; use `--chromium /caminho` se necessário. Exemplo público:

```sh
node scripts/captura/capturar.mjs --url https://stargate.church \
  --saida _provas/STAR-119 --limite 100 --timeout 20000 --duracao 3 \
  --sha SHA_DO_CODIGO_COMPROVADAMENTE_EM_EXECUCAO
```

Informe o SHA só quando houver evidência da versão em execução; sem ele o manifesto identifica o SHA local como tal. `--limite` controla o máximo de URLs descobertas (1–1000); `--timeout` é o prazo de navegação em ms (1000–120000); `--duracao` são segundos de vídeo (1–30). O limite pode truncar o mapa; amplie-o e repita para uma cobertura maior. Redirecionamentos internos são registrados como aliases HTTP e o destino entra na fila, respeitando o limite; uma falha por página/viewport é registrada sem interromper os demais. Se `robots.txt` não estiver acessível (exceto 404/410), a execução fecha sem capturar. O sitemap é opcional e links internos completam a descoberta. `robots.txt` é respeitado para navegação; só GET/HEAD são permitidos; XHR, fetch, WebSockets e chamadas similares são bloqueados, sem links de administração, conta, saída, remoção, redefinição ou outras ações perigosas. Queries e fragmentos não entram no catálogo; URLs externas, com credenciais ou identificadores de risco não são seguidas. Recursos externos são bloqueados, para evitar contatos de terceiros: isso pode alterar imagens/fontes, e os totais de bloqueios/falhas ficam no manifesto.

Cada viewport registra URL final normalizada, HTTP final e cadeia de redirecionamentos internos observada pelo navegador; aliases registram a cadeia na página. A versão implantada fica explicitamente desconhecida sem SHA fornecido, e um SHA informado pelo operador não é verificado automaticamente. A URL final descreve a navegação observada, não autentica o conteúdo ou a versão servida.

Espera-se o HTML, fontes por até 3 s, uma passagem pelo fim da página para acionar lazy loading, retorno ao topo e 0,5 s de assentamento. Um ponto de 1 px quase transparente força quadros do vídeo em páginas estáticas, depois da imagem. As capturas não comprovam interações, conteúdo além do limite, autenticidade do SHA informado ou desempenho. Se houver erros ou ativos bloqueados, revise-os antes de usar o catálogo como evidência.

## Membros

`--storage-state /caminho/protegido/state.json` aceita o formato Playwright `cookies`/`origins`, produzido separadamente por quem possui acesso. O arquivo deve estar fora de qualquer repositório Git, com permissão 0600. Nenhum cookie ou sessão é escrito no relatório. Antes das capturas, endereços de e-mail visíveis no texto e nos campos são substituídos; imagens, conteúdo dinâmico posterior e outros dados pessoais ainda exigem revisão privada. Sem state, só há captura pública: o manifesto não comprova conteúdo de membros. Com state, `--saida` deve ser uma pasta protegida fora de qualquer Git; ela recebe permissão 0700 e o catálogo é marcado privado. Não copie os artefatos privados para um catálogo ou repositório público. Crie, utilize e descarte o state por canal protegido.

## Comparar e preservar

```sh
node scripts/captura/verificar.mjs rodada-depois/manifest.json
node scripts/captura/comparar.mjs rodada-antes/manifest.json rodada-depois/manifest.json comparacao.json
npm test --prefix scripts/captura
```

A comparação lista URLs comuns, novas e ausentes e compara os hashes das imagens por viewport; mudanças de hash não são diagnóstico visual. Compare apenas a mesma origem e escopo. Comparações privadas também devem ficar fora do Git.

Cada pasta contém artefatos com nomes relativos e hashes SHA-256: guarde a pasta completa num armazenamento acessível à equipe, versionada por data e hash, preservando `index.html` e os caminhos relativos; versionar só o manifesto deixaria links quebrados. Antes de publicar qualquer catálogo, confirme escopo público e a ausência de dados privados. Vídeos grandes não entram no Git por padrão: uma rodada local ignorada não é uma entrega versionada. Caso se use Git LFS ou armazenamento externo, registre o endereço recuperável, hash e política de acesso; não invente um endereço de armazenamento. O diretor analisa o catálogo salvo, sem navegar no site.
