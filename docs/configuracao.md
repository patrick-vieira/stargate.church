# Configuração por variáveis de ambiente

## STATIC_ROOT (STAR-35)
Pasta onde o `collectstatic` escreve (e de onde o WhiteNoise serve).

- **Ausente:** `<projecto>/staticfiles` (comportamento histórico, inalterado).
- **Definida:** o valor é usado como caminho, p. ex. `STATIC_ROOT=/var/www/stargate/static`.
- Não a deixes **vazia** no `.env`: vazio não conta como ausente e dá a pasta actual. Comenta a linha ou omite-a.

Definição em `config/settings/base.py`; exemplo em `.env.example`.

## STARGATE_PECAS_ORIGENS (STAR-124)
Origens cujas peças interativas podem ser embutidas num artigo (campo «URL da peça interativa»), separadas por vírgula.

- **Ausente:** `https://games.easyon.shop`.
- **Definida:** substitui o padrão. Comparação exata de esquema, host e porta; subdomínio, outro esquema ou outra porta não entram.
- **Vazia:** nenhuma peça entra nas páginas; os artigos mostram a arte.
- O admin recusa uma origem fora da lista, e a página confere de novo ao ler.
- Só entram origens `https` válidas (`http` apenas para `localhost` e `127.0.0.1`, nas provas locais, porque no navegador uma regra `http` também vale para `https`); `http` externa é ignorada, com aviso no log. O host só pode ter letras, números, ponto e hífen; o resto é ignorado. A página com peça envia `Content-Security-Policy: frame-src <origens>; connect-src 'self' <origens>`, para o quadro não seguir redirecionamento a outro domínio.
- **A peça precisa liberar a leitura (CORS):** a página sonda o endereço com `fetch` em modo `cors`, sem credenciais, e só mostra o quadro se a resposta for `ok`. O servidor da peça deve devolver `Access-Control-Allow-Origin` com a origem do Stargate (ou `*`). Sem o cabeçalho, com resposta 4xx/5xx, com falha de rede ou depois de 6 s sem resposta, entra a ilustração do tema com o aviso. Sem JavaScript, ficam o quadro, a transcrição e o link.
- O quadro usa `sandbox="allow-scripts allow-same-origin"`: sem janelas novas, navegação do topo, formulários nem downloads; a tela cheia vai pelo `allowfullscreen`. Só com `allow-scripts` a peça real abria escura e sem os personagens, por isso o `allow-same-origin` entra. **A origem do próprio site nunca pode entrar na lista:** com `allow-same-origin`, uma peça do mesmo domínio escaparia do `sandbox` e agiria como o site.

Definição em `config/settings/base.py`; exemplo em `.env.example`.
