"""Regras de leitura do portal: o que aparece na home e na página de artigo."""

import re
from html import unescape
from html.parser import HTMLParser

from django.core.paginator import Paginator
from django.db.models import Case, Exists, F, OuterRef, Q, When
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe
from django.utils.text import slugify

from core import seo

from .arte import ARTES, arte_do_artigo
from .artes_internas import inserir_artes
from .models import Artigo, NumeroDestaque, Tema
from .templatetags.realce import sem_realce

TOTAL_FUTURO_HOJE = 4
TOTAL_SEGUINTES_ABERTURA = 3
POR_PAGINA_ULTIMAS = 6
TOTAL_RELACIONADOS = 3
TOTAL_NUMEROS = 4

_H2 = re.compile(r"<h2(?P<attrs>[^>]*)>(?P<texto>.*?)</h2>", re.IGNORECASE | re.DOTALL)
_ID = re.compile(r"""\sid\s*=\s*["'](?P<id>[^"']+)["']""", re.IGNORECASE)
_P_ABRE = re.compile(r"<p\b[^>]*>", re.IGNORECASE)
_NEGRITO_ABRE = re.compile(r"\s*<(?:strong|b)\b", re.IGNORECASE)


def capitular_cabe(corpo):
    """Diz se o 1.º parágrafo pode levar letra capitular.

    Não pode quando abre em <strong>/<b> (ex.: «<strong>FICÇÃO.</strong> …»):
    a capitular arrancaria a 1.ª letra da palavra em negrito e partia-a.
    """
    abre = _P_ABRE.search(corpo or "")
    return not (abre and _NEGRITO_ABRE.match(corpo, abre.end()))


def hoje():
    return timezone.localdate()


def temas_do_menu():
    """Temas na ordem em que foram cadastrados (a ordem do menu)."""
    return list(Tema.objects.order_by("pk"))


def artigos_publicados():
    """Só artigos publicados, do mais recente para o mais antigo."""
    return (
        Artigo.objects.filter(estado=Artigo.Estado.PUBLICADO)
        .select_related("autor")
        .prefetch_related("temas")
        .order_by(F("publicado_em").desc(nulls_last=True), "-pk")
    )


def artigos_indexaveis():
    """Publicados que podem ir a buscadores (sitemap e RSS).

    A demonstração continua visível no site, mas não é notícia: fica de fora.
    """
    return artigos_publicados().exclude(demonstracao=True)


def temas_indexaveis():
    """Temas com pelo menos um artigo indexável (mapa do site e noindex).

    Um tema só com demonstração, rascunho ou vazio fica de fora; volta sozinho
    quando ganha um artigo real publicado. Usa `artigos_indexaveis()`, sem
    repetir o filtro, e Exists para não duplicar tema por causa da junção.
    """
    com_artigo = artigos_indexaveis().filter(temas=OuterRef("pk"))
    return Tema.objects.filter(Exists(com_artigo)).order_by("pk")


def meta_do_artigo(request, artigo):
    """Description, canonical e Open Graph do artigo (STAR-78)."""
    return seo.meta(
        request,
        sem_realce(artigo.titulo),
        artigo.get_absolute_url(),
        artigo.resumo,
        artigo.corpo,
        tipo="article",
        imagem=arte_do_artigo(artigo)["url"],
    )


def manchete():
    """O destaque publicado mais recente; sem destaque, o artigo mais recente."""
    publicados = artigos_publicados()
    return publicados.filter(destaque=True).first() or publicados.first()


def futuro_hoje(manchete_atual, limite=TOTAL_FUTURO_HOJE):
    """Os artigos mais recentes, sem a manchete."""
    recentes = artigos_publicados()
    if manchete_atual:
        recentes = recentes.exclude(pk=manchete_atual.pk)
    return list(recentes[:limite])


def abertura_do_dia():
    """A manchete e as três seguintes, para a abertura da página inicial.

    A manchete é notícia real (nem demonstração nem ficção). Ganha a que tem arte
    própria, destaque primeiro e depois a data; sem nenhuma com arte, a mais
    recente. As seguintes são as mais recentes, sem demonstração.
    """
    com_arte = ~Q(imagem_url="") | Q(slug__in=[arte.slug for arte in ARTES])
    atual = (
        artigos_indexaveis()
        .filter(ficcao=False)
        .order_by(
            Case(When(com_arte, then=0), default=1),
            Case(When(com_arte, then="destaque"), default=False).desc(),
            F("publicado_em").desc(nulls_last=True),
            "-pk",
        )
        .first()
    )
    if atual is None:
        return []
    seguintes = artigos_indexaveis().exclude(pk=atual.pk)
    return [atual, *seguintes[:TOTAL_SEGUINTES_ABERTURA]]


def ultimas(excluidos, pagina, por_pagina=POR_PAGINA_ULTIMAS):
    """Página de «Últimas notícias», sem os artigos já exibidos acima."""
    ids = [artigo.pk for artigo in excluidos if artigo]
    paginador = Paginator(artigos_publicados().exclude(pk__in=ids), por_pagina)
    return paginador.get_page(pagina)


def artigos_do_tema(tema, pagina, por_pagina=POR_PAGINA_ULTIMAS * 2):
    paginador = Paginator(artigos_publicados().filter(temas=tema), por_pagina)
    return paginador.get_page(pagina)


def relacionados(artigo, limite=TOTAL_RELACIONADOS):
    """Artigos publicados que partilham algum tema com o dado."""
    return list(
        artigos_publicados()
        .filter(temas__in=artigo.temas.all())
        .exclude(pk=artigo.pk)
        .distinct()[:limite]
    )


def _numeros_ativos():
    """Regra única: a seção de números e o link do rodapé usam só os ativos."""
    return NumeroDestaque.objects.filter(ativo=True)


def numeros_destaque(limite=TOTAL_NUMEROS):
    return list(_numeros_ativos().select_related("tema")[:limite])


def ha_numeros_destaque():
    return _numeros_ativos().exists()


def processar_corpo(corpo, slug=None):
    """Garante um id em cada <h2> e devolve (html, [(id, texto), ...]).

    O corpo é HTML editorial confiável (escrito pela redação), por isso é
    marcado como seguro. Com `slug`, as artes internas do catálogo entram depois
    do bloco da sua frase (STAR-146); o corpo gravado não muda.
    """
    indice = []
    usados = set()
    # Âncoras editoriais têm prioridade, mesmo se aparecem depois de um título
    # sem id. Num id editorial repetido, a primeira ocorrência mantém o destino.
    reservados = _ids_editoriais(corpo or "")

    def com_id(encontrado):
        attrs = encontrado.group("attrs")
        texto = unescape(strip_tags(encontrado.group("texto"))).strip()
        existente = _ID.search(attrs)
        if existente:
            ancora = existente.group("id")
            if ancora in usados:
                ancora = _ancora_livre(ancora, usados | reservados)
                inicio, fim = existente.span("id")
                attrs = attrs[:inicio] + ancora + attrs[fim:]
        else:
            ancora = _ancora_livre(slugify(texto) or "secao", usados | reservados)
            attrs = f'{attrs} id="{ancora}"'
        usados.add(ancora)
        indice.append((ancora, texto))
        return f"<h2{attrs}>{encontrado.group('texto')}</h2>"

    html = _H2.sub(com_id, corpo or "")
    if slug:
        html = inserir_artes(html, slug)
    return mark_safe(html), indice


class _IdsEditoriais(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        self.ids.update(valor for nome, valor in attrs if nome == "id" and valor)

    handle_startendtag = handle_starttag


def _ids_editoriais(corpo):
    parser = _IdsEditoriais()
    parser.feed(corpo)
    return parser.ids


def _ancora_livre(base, usados):
    ancora, n = base, 2
    while ancora in usados:
        ancora = f"{base}-{n}"
        n += 1
    return ancora
