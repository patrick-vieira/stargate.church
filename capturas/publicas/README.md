# Catálogos públicos

`2026-12-12-amostra/` é uma amostra autocontida de uma página pública, limitada intencionalmente a uma URL. Abra `index.html` no navegador; `manifest.json` contém horários, viewports, HTTP, recursos bloqueados, versões e hashes. O SHA identificado é do checkout local e não comprova o deploy. A ferramenta de verificação confere os arquivos e quadros dos vídeos.

Não há sessão nem prova de membros nesta pasta. A amostra não representa o mapa completo. Rodadas maiores devem ser guardadas integralmente em armazenamento acessível com o manifesto e caminhos preservados; não commitar vídeos grandes sem uma decisão explícita de armazenamento. A execução em `_provas` não é um arquivo versionado no Git.

A imagem da URL `/` mostra o portal de séries. Isso é compatível com o checkout: `core.urls` aponta a raiz para `home`, que renderiza `core/portal.html` com o título “As séries do Stargate”. Esta correspondência local não comprova qual código estava implantado no servidor no momento da captura. A amostra foi produzida por uma versão anterior do capturador, conforme o hash no manifesto.

O inventário do pacote local da rodada integral e o procedimento pendente de preservação estão em `2026-12-12-rodada-integral.md`.

`2026-12-12-amostra-head-4d1300c/` é uma nova rodada pública de uma URL com o capturador do commit `4d1300cd11d1d81f26382456a11b15e1a1b5fcf2`. Em ambos os viewports, o navegador registrou URL final `https://stargate.church/`, HTTP 200 e cadeia HTTP de redirecionamentos vazia; a imagem mostra o portal de séries. O manifesto declara a versão implantada desconhecida. O limite foi atingido e houve um recurso bloqueado e um falho por viewport. Não há sessão Membros. O verificador confirmou quatro arquivos e quadros nos dois vídeos.
