"""Cenários fictícios compartilhados pela extração e pelos testes de CSS."""

from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta

TEMAS = ("futuro", "ia", "energia", "saude", "espaco", "clima")
ARTIGO_SLUG = "prova-css-noticias"
IMAGEM = "https://exemplo.invalid/prova-css.webp"
AUDIO = "https://exemplo.invalid/prova-css.mp3"
# Origem fixa: o CSS gerado não pode depender de STARGATE_PECAS_ORIGENS.
ORIGEM_PECA = "https://pecas.exemplo.invalid"


def criar_cenario():
    from noticias.models import Artigo, Autor, Fonte, Tema

    autor = Autor.objects.create(nome="Autora fictícia", slug="autora-prova-css")
    fonte = Fonte.objects.create(
        nome="Fonte fictícia da prova",
        url="https://exemplo.invalid/fonte-css",
        confiavel=True,
        data=date(2026, 10, 18),
        descricao="Afirmação fictícia.",
    )
    temas = {
        slug: Tema.objects.create(nome=slug.capitalize(), slug=slug) for slug in TEMAS
    }
    base = datetime(2026, 10, 18, 12, tzinfo=UTC)
    artigos = []
    for i in range(19):
        artigo = Artigo.objects.create(
            titulo="Uma *ideia* para o futuro" if i == 0 else f"Notícia fictícia {i}",
            slug=ARTIGO_SLUG if i == 0 else f"prova-css-{i}",
            autor=autor,
            resumo="Resumo fictício da prova de CSS.",
            corpo=(
                "<p>Texto fictício.</p><h2>Depois da abertura</h2>"
                "<p>Corpo da prova.</p>"
            ),
            estado=Artigo.Estado.PUBLICADO,
            destaque=i == 0,
            publicado_em=base - timedelta(days=i),
        )
        artigo.fontes.add(fonte)
        artigo.temas.add(temas["energia"] if i < 14 else temas[TEMAS[i - 14]])
        artigos.append(artigo)
    rascunho = Artigo.objects.create(
        titulo="Rascunho fictício",
        slug="prova-css-rascunho",
        autor=autor,
        estado=Artigo.Estado.RASCUNHO,
    )
    return {"artigo": artigos[0], "temas": temas, "fonte": fonte, "rascunho": rascunho}


@contextmanager
def variante_temporaria():
    from django.db import transaction

    with transaction.atomic():
        yield
        transaction.set_rollback(True)


def renderizar_variantes(client, pages, resolver):
    from django.contrib.auth import get_user_model
    from django.test import Client, override_settings
    from django.urls import reverse

    from noticias.models import Artigo, Fonte

    cenario = criar_cenario()
    principal, temas = cenario["artigo"], cenario["temas"]
    result = {name: [] for name in pages}

    def guardar(name, url):
        response = client.get(url)
        if response.status_code != 200:
            raise ValueError(f"{name}: HTTP {response.status_code} em {url}")
        result[name].append(response.content.decode())

    for style in sorted({name.rsplit("-", 1)[-1] for name in pages}):
        names = {kind: f"{kind}-{style}" for kind in ("noticias", "tema", "artigo")}
        urls = {kind: resolver(pages[name]) for kind, name in names.items()}
        for slug, tema in temas.items():
            with variante_temporaria():
                principal.temas.set([tema])
                guardar(names["noticias"], urls["noticias"])
                guardar(names["artigo"], urls["artigo"])
                guardar(
                    names["tema"],
                    reverse("noticias:tema", args=[slug]) + f"?estilo={style}",
                )
        for fields in (
            {"ficcao": True},
            {"demonstracao": True},
            {"imagem_url": IMAGEM, "audio_url": AUDIO, "resumo": ""},
        ):
            with variante_temporaria():
                Artigo.objects.filter(pk=principal.pk).update(**fields)
                guardar(names["noticias"], urls["noticias"])
                guardar(names["artigo"], urls["artigo"])
        with (
            variante_temporaria(),
            override_settings(STARGATE_PECAS_ORIGENS=[ORIGEM_PECA]),
        ):
            peca = ORIGEM_PECA + "/embed/prova-css/"
            Artigo.objects.filter(pk=principal.pk).update(peca_url=peca)
            guardar(names["artigo"], urls["artigo"])
        with variante_temporaria():
            principal.temas.clear()
            guardar(names["noticias"], urls["noticias"])
            guardar(names["artigo"], urls["artigo"])
        with variante_temporaria():
            Fonte.objects.filter(pk=cenario["fonte"].pk).update(confiavel=False)
            guardar(names["artigo"], urls["artigo"])
        guardar(names["noticias"], urls["noticias"] + "&pagina=2")
        guardar(names["tema"], urls["tema"] + "&pagina=2")
        with variante_temporaria():
            Artigo.objects.exclude(pk=principal.pk).update(
                estado=Artigo.Estado.RASCUNHO
            )
            guardar(names["noticias"], urls["noticias"])
        with variante_temporaria():
            Artigo.objects.all().update(estado=Artigo.Estado.RASCUNHO)
            guardar(names["noticias"], urls["noticias"])
            guardar(names["tema"], urls["tema"])
    usuario = get_user_model().objects.create_user(username="prova-css", password=None)
    autenticado = Client(**client.defaults)
    autenticado.force_login(usuario)
    for style in sorted({name.rsplit("-", 1)[-1] for name in pages}):
        name = f"artigo-{style}"
        response = autenticado.get(resolver(pages[name]))
        if response.status_code != 200:
            raise ValueError(f"{name}: HTTP {response.status_code} autenticado")
        result[name].append(response.content.decode())
    return result
