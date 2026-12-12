# Guia do percurso · STAR-117

O hub da série `ia-na-ficcao` usa um único glifo decorativo dentro da navegação
do percurso. Reutiliza a arte Stargate `static/rive/narrador.riv` (STAR-38), sem
modificar o binário e sem criar arte nova. Os posts continuam com seu narrador.
Os links, o mapa e o foco são HTML; o canvas tem `aria-hidden` no contêiner.
Nenhum valor representa leitura concluída: `progresso` e `era` permanecem zero.

## Contrato de estado

ViewModel `Narrador`, máquina `State Machine 1`, runtime Canvas 2.35.0 local.

| Entrada | Tipo / inicial | Origem real / efeito |
| --- | --- | --- |
| `humor` | Number, 0 | 0 repouso; 1 foco ou ponteiro em link/summary; 2 pointerdown ou click de link. O asset transforma giro e escala. |
| `cor` | Color, ARGB | Cor computada do glifo após atualizar `data-estado`: tokens `--sg-coral-ink`, `--sg-tinta`, `--sg-ceu`. O asset colore suas formas. |
| `era`, `progresso` | Number, 0 | Constantes; não representam progresso de leitura. |

Sair da navegação sem foco interno volta a zero. O estado é guardado antes do
carregamento e aplicado no `onLoad`. Ativação por teclado usa o click nativo do
link. O SVG mantém a mesma cor via CSS, inclusive em redução de movimento.

## Carregamento e ciclo de vida

O runtime, wasm e asset só são pedidos após interação, documento carregado,
glifo visível, aba ativa, movimento permitido e controle do hub sem pausa.
Uma guarda impede cargas concorrentes. Há uma instância no piloto; não se
instancia o narrador flutuante nessa página. Pausa, interseção, visibilidade e
mudança da preferência de movimento sincronizam play/pause. O CSS mostra o SVG
quando movimento reduzido está ativo. Reduzido desde o início não pede runtime.

`pagehide.persisted` pausa sem destruir; `pageshow.persisted` retoma conforme
as condições atuais. Saída definitiva desconecta observadores/listeners e limpa
a instância, inclusive se o asset terminar de carregar depois da saída. Falhas
de runtime, wasm, asset ou contrato conservam SVG e navegação funcional.

A técnica de contrato explícito e ciclo de vida foi consultada em vista de
jogo e contrato RPG; não há código, personagem, imagem ou dependência do jogo.

## Verificação real e limite

As provas locais usam Django Client com fixtures e SQLite em memória, Chrome
headless por pipe e Puppeteer, interceptando apenas ativos locais, com CORS para
`setContent`. Não há servidor nem dependência de CDN. Instrumentação de inspeção
é restrita ao harness, não ao JavaScript público.

O renderer Canvas do runtime enfileira comandos: `renderer.flush()` é vazio e
o raster é executado ao final do requestAnimationFrame interno. Ler pixels
sincronamente após `draw()` mede o quadro anterior. O harness corrigido agenda
o desenho nesse RAF, avança **zero segundos**, espera o fim do flush e então
lê o canvas. Compara repouso repetido (delta zero), estados distintos, e cada
entrada visual isoladamente. Isso exclui a respiração temporal como causa.

Capturas e logs ficam na pasta local de provas STAR-117. Interseção é real;
visibilidade da aba e restauração BFCache são eventos simulados sobre a instância
real, não homologação de navegação BFCache entre documentos. Não foram medidos
LCP ou fps nem feita avaliação visual em produção.

Para repetir em ambiente com Python/Django, Puppeteer Core e Chrome já instalados:

```sh
python scripts/provar_guia_html.py
PUPPETEER_CORE=/caminho/local/puppeteer-core node scripts/provar_guia_real.cjs
```

`CHROME` pode apontar para o binário local; o padrão é `/usr/bin/google-chrome`.
O harness aborta pedidos fora da origem fictícia e responde com os arquivos da
árvore atual. Cada captura corresponde a essa árvore, sem depender de rede.
