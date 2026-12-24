"""Arte própria por notícia, ligada ao slug (STAR-139).

Uma regra só, nesta ordem: `imagem_url` do artigo; senão a arte própria do slug
(`static/img/noticias/<slug>.webp`, listada em ARTES); senão a ilustração do
tema, que o molde `_arte.html` desenha quando não recebe imagem.

Séries seguem a mesma regra, com `capa` no lugar de `imagem_url` e o catálogo
ARTES_SERIES (`static/img/series/<slug>.webp`).

Nada é gravado no artigo e não há consulta nova ao banco.
"""

from dataclasses import dataclass

from django.templatetags.static import static

PASTA_ARTES = "img/noticias"
PASTA_ARTES_SERIES = "img/series"
LARGURA_ARTE = 1600
LARGURA_ARTE_PEQUENA = 800
LEGENDA_ARTE_IA = "Ilustração gerada por IA"


@dataclass(frozen=True)
class PontosFio:
    """Onde o fio da página inicial toca a capa, em coordenadas 800×534.

    `entra` e `sai` são «x y x2 y2»: o ponto na borda lateral e um segundo ponto
    da linha, que dá a direção. `entrada` é a altura do fio na borda da página.
    """

    entra: str
    sai: str
    entrada: int
    espessura: int


@dataclass(frozen=True)
class ArtePropria:
    slug: str
    alt: str
    origem: str
    # Só para capa com linha desenhada de borda a borda; sem isto, altura padrão.
    fio: PontosFio | None = None
    pasta = PASTA_ARTES

    @property
    def caminho(self):
        return f"{self.pasta}/{self.slug}.webp"

    @property
    def caminho_pequeno(self):
        return f"{self.pasta}/{self.slug}-{LARGURA_ARTE_PEQUENA}.webp"

    @property
    def conjunto(self):
        """Valor de `srcset`: a versão pequena e a grande, com a largura de cada uma."""
        return (
            f"{static(self.caminho_pequeno)} {LARGURA_ARTE_PEQUENA}w, "
            f"{static(self.caminho)} {LARGURA_ARTE}w"
        )


class ArteSerie(ArtePropria):
    """Arte própria de série; só muda a pasta."""

    pasta = PASTA_ARTES_SERIES


# Catálogo das artes próprias. Para acrescentar uma: ponha o arquivo em
# static/img/noticias/<slug>.webp (1600 px de largura), gere a de 800 px com
# `python3 scripts/capas_800.py` (STAR-152) e inclua aqui uma linha, por exemplo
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
        fio=PontosFio(
            entra="0 361 25 343",
            sai="800 368.3 794 365.3",
            entrada=398,
            espessura=9,
        ),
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
    ArtePropria(
        slug="alphagenome-2-le-o-dna-celula-a-celula",
        alt=(
            "Ilustração: uma célula grande, de contorno irregular, com uma dupla "
            "hélice de DNA dourada inteira dentro do núcleo, cercada por partes de "
            "quatro células de outras formas."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="nasa-abre-modelo-de-ia-bridgerna-para-pesquisa-medica",
        alt=(
            "Ilustração: um capacete de astronauta vazio e um microscópio sobre uma "
            "bancada, ligados por uma fita dourada de RNA em arco, com hastes creme "
            "e coral penduradas."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="renovaveis-abastecem-62-por-cento-do-consumo-em-portugal",
        alt=(
            "Ilustração: um fio dourado sai da água de uma represa, passa pela "
            "barragem, corre enterrado sob um painel solar e um aerogerador e sobe "
            "até uma janela acesa num prédio."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="blue-ghost-pousou-na-lua-com-10-instrumentos-da-nasa",
        alt=(
            "Ilustração: módulo cor de cobre, de quatro pernas, em pé sobre o solo "
            "cinzento da Lua sob céu azul escuro. Um fio dourado desce do alto e "
            "vira uma linha nivelada sob os quatro pés."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="bebe-recebeu-edicao-genetica-desenhada-so-para-ele",
        alt=(
            "Ilustração: um fio dourado atravessa um fígado sobre fundo violeta. "
            "Sob o fio, nove barras como letras de DNA: oito brancas e a do meio "
            "verde-azulada."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="alphagenome-preve-efeitos-de-variantes-do-dna",
        alt=(
            "Ilustração: dupla hélice de DNA dourada sobre fundo verde acinzentado, "
            "aberta no meio. Ali se veem cinco pares de letras, em blocos creme e "
            "verde-escuros; um só bloco, no par do centro, é vermelho."
        ),
        origem="Gerada por IA",
    ),
    ArtePropria(
        slug="o-que-e-a-igreja-stargate",
        alt=(
            "Ilustração: uma mesa comprida de madeira ao ar livre, ao amanhecer, com "
            "oito cadeiras diferentes e vazias e oito folhas em branco ligadas por um "
            "fio dourado."
        ),
        origem="Gerada por IA",
        fio=PontosFio(
            entra="0 309.5 12 306.7",
            sai="800 309.5 793 308.5",
            entrada=345,
            espessura=4,
        ),
    ),
)

ARTES_SERIES = (
    ArteSerie(
        slug="ia-na-ficcao",
        alt=(
            "Ilustração: um livro sanfonado aberto em oito painéis, um para cada "
            "episódio, costurados por um fio dourado."
        ),
        origem="Gerada por IA",
    ),
)


def _por_slug():
    return {arte.slug: arte for arte in ARTES}


def fio_do_artigo(artigo):
    """Pontos do fio na capa própria do artigo; None quando vale outra imagem."""
    if artigo.imagem_url:
        return None
    arte = _por_slug().get(artigo.slug)
    return arte.fio if arte else None


def arte_do_artigo(artigo):
    """Qual imagem vale para o artigo: dict com url, srcset, alt e propria.

    `url` vazia = sem imagem, vale a ilustração do tema. `alt` só vem preenchido
    na arte própria; `propria` é verdadeiro só nela. `srcset` (as versões de 800 e
    1600 px) só existe na arte própria; vazio quando a imagem vem de `imagem_url`.
    `url` é sempre a de 1600 px (serve também à imagem de compartilhamento).
    """
    vazio = {"url": "", "srcset": "", "alt": "", "propria": False}
    if artigo is None:
        return vazio
    if artigo.imagem_url:
        return {**vazio, "url": artigo.imagem_url}
    arte = _por_slug().get(artigo.slug)
    if arte:
        return {
            "url": static(arte.caminho),
            "srcset": arte.conjunto,
            "alt": arte.alt,
            "propria": True,
        }
    return vazio


def arte_da_serie(serie):
    """Arte própria da série, quando ela não tem `capa`: dict com url, srcset e alt.

    `url` vazia = sem arte própria (há `capa`, ou o slug não está no catálogo).
    """
    arte = None if serie.capa else {a.slug: a for a in ARTES_SERIES}.get(serie.slug)
    if arte is None:
        return {"url": "", "srcset": "", "alt": ""}
    return {"url": static(arte.caminho), "srcset": arte.conjunto, "alt": arte.alt}
