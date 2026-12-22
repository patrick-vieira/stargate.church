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
- Só entram origens http(s) válidas, com host de letras, números, ponto e hífen; o resto é ignorado. A página com peça envia `Content-Security-Policy: frame-src <origens>; connect-src 'self' <origens>`, para o quadro não seguir redirecionamento a outro domínio.
- O quadro usa `sandbox="allow-scripts"`. **Nunca ponha a origem do próprio site na lista:** com `allow-scripts` a peça roda isolada, mas uma peça do mesmo domínio poderia agir como o site.

Definição em `config/settings/base.py`; exemplo em `.env.example`.
