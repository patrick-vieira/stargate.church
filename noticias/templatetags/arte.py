from django import template

from noticias.arte import LEGENDA_ARTE_IA, arte_da_serie, arte_do_artigo

register = template.Library()


@register.simple_tag
def arte_artigo(artigo):
    """A imagem que vale para o artigo (ver noticias.arte)."""
    return arte_do_artigo(artigo)


@register.simple_tag
def arte_serie(serie):
    """A arte própria da série (ver noticias.arte)."""
    return arte_da_serie(serie)


@register.simple_tag
def legenda_arte_ia():
    return LEGENDA_ARTE_IA


# Largura pintada da capa do cartão (STAR-152). No celular o cartão fica em 260 px de
# propósito: a capa de 800 px basta e a lista não volta a pesar. A partir de 641 px o
# cartão comum declara 20vw (46vw até 1024 px, com duas colunas). Na grade de três
# colunas ele pinta cerca de 30% da janela: em tela densa e larga a capa de 800 px fica
# um pouco esticada. O cartão que a última linha da grade estica ocupa cerca de 46%.
SIZES_CELULAR = "(max-width: 640px) 260px"
SIZES_CARTAO = f"{SIZES_CELULAR}, (max-width: 1024px) 46vw, 20vw"
SIZES_CARTAO_LARGO = f"{SIZES_CELULAR}, 46vw"


@register.simple_tag
def sizes_cartao(laco, destaque=False):
    """O `sizes` da capa do cartão. `laco` é o `forloop` da grade de 3 colunas.

    Na grade a partir de 1025 px (seis colunas), o último cartão ocupa a linha toda
    (posição 3n+1) ou metade dela (posição 3n+2), e o penúltimo, em posição 3n+1,
    divide a última linha com o último: esses pintam a capa larga. Até 1024 px o
    cartão largo tem a largura do comum, então o `sizes` é o mesmo.
    """
    if destaque or not isinstance(laco, dict):
        return SIZES_CARTAO
    posicao = laco["counter0"] % 3
    ultimo = laco["revcounter0"] == 0
    penultimo = laco["revcounter0"] == 1
    if (ultimo and posicao in (0, 1)) or (penultimo and posicao == 0):
        return SIZES_CARTAO_LARGO
    return SIZES_CARTAO
