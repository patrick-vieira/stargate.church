"""Arte própria por notícia, ligada ao slug (STAR-139).

Uma regra só, nesta ordem: `imagem_url` do artigo; senão a arte própria do slug
(`static/img/noticias/<slug>.webp`, listada em ARTES); senão a ilustração do
tema, que o molde `_arte.html` desenha quando não recebe imagem.

Nada é gravado no artigo e não há consulta nova ao banco.
"""

from dataclasses import dataclass

from django.templatetags.static import static

PASTA_ARTES = "img/noticias"
LEGENDA_ARTE_IA = "Ilustração gerada por IA"


@dataclass(frozen=True)
class ArtePropria:
    slug: str
    alt: str
    origem: str

    @property
    def caminho(self):
        return f"{PASTA_ARTES}/{self.slug}.webp"


# Catálogo das artes próprias. Para acrescentar uma: ponha o arquivo em
# static/img/noticias/<slug>.webp e inclua aqui uma linha, por exemplo
#     ArtePropria(slug="o-slug", alt="Descrição", origem="Gerada por IA"),
ARTES = (
    ArtePropria(
        slug="europa-clipper-passa-rente-a-terra-a-caminho-de-jupiter",
        alt=(
            "Ilustração: a sonda Europa Clipper, com antena redonda e duas longas "
            "asas de cinco painéis solares cada, segue um fio dourado que faz um "
            "arco largo por cima da Terra, azul-esverdeada e com nuvens claras."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="bepicolombo-entra-em-orbita-de-mercurio",
        alt=(
            "Ilustração: Mercúrio, cinza-acastanhado e cheio de crateras, numa "
            "ponta de uma órbita dourada muito alongada; na outra, duas naves "
            "claras, uma atrás da outra, sobre o fio."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="hera-chega-aos-asteroides-didymos-e-dimorphos",
        alt=(
            "Ilustração: uma sonda no canto de um percurso dourado em forma de "
            "gravata-borboleta, abaixo de um asteroide grande e de outro bem menor."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="dragonfly-ganha-olhos-para-explorar-tita",
        alt=(
            "Ilustração: uma aeronave robótica de rotores, com duas câmeras "
            "redondas na frente, paira sobre dunas escuras, sob névoa alaranjada; "
            "um fio dourado desenha a crista de uma duna."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="lhcb-indicios-decaimento-um-em-dez-bilhoes",
        alt=(
            "Ilustração: de um ponto claro saem dois traços dourados, em V deitado,"
            " que atravessam por fendas quatro placas largas, azul-escuras e "
            "vermelhas, uma atrás da outra; em volta do ponto, oito bolinhas lilás."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="mapa-mundial-dos-tipos-de-floresta-a-10-metros",
        alt=(
            "Ilustração: floresta vista de cima, com copas irregulares de um lado e"
            " árvores plantadas em fileiras do outro, separadas por um fio dourado."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="primeira-terapia-genetica-para-sindrome-de-sanfilippo-tipo-a",
        alt=(
            "Ilustração: um tecido trançado em tons de framboesa e vinho em que "
            "falta uma faixa; um fio dourado, de ponta enrolada, começa a ocupar o "
            "lugar vazio e ainda não chega ao fim."
        ),
        origem="Gerada por IA",
    ),
)


def _por_slug():
    return {arte.slug: arte for arte in ARTES}


def arte_do_artigo(artigo):
    """Qual imagem vale para o artigo: dict com url, alt e propria.

    `url` vazia = sem imagem, vale a ilustração do tema. `alt` só vem preenchido
    na arte própria; `propria` é verdadeiro só nela.
    """
    if artigo is None:
        return {"url": "", "alt": "", "propria": False}
    if artigo.imagem_url:
        return {"url": artigo.imagem_url, "alt": "", "propria": False}
    arte = _por_slug().get(artigo.slug)
    if arte:
        return {"url": static(arte.caminho), "alt": arte.alt, "propria": True}
    return {"url": "", "alt": "", "propria": False}
