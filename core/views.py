import json
import os

from django.db.models import Exists, OuterRef, Prefetch
from django.http import Http404, HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from leitores.tecto import exige_tecto

from . import placar, seo
from .imersivo import destinos_hub, libs_opcionais
from .models import Ato, Episodio, PostImersivo, Serie, VotoPlacar
from .servicos.abertura import montar_abertura
from .servicos.percurso import episodios_disponiveis, percurso

# Efeito de página inteira → template próprio (STAR-41, STAR-42).
TEMPLATES_ATMOSFERA = {
    Ato.Efeito.ATMOSFERA: "core/imersivo_maquina_fria.html",
    Ato.Efeito.ATMOSFERA_GUERRA: "core/imersivo_guerra_maquinas.html",
    Ato.Efeito.ATMOSFERA_SER_HUMANO: "core/imersivo_ser_humano.html",
    Ato.Efeito.ATMOSFERA_ESCOLHAS: "core/imersivo_escolhas.html",
    Ato.Efeito.ATMOSFERA_IA_AFETIVA: "core/imersivo_ia_afetiva.html",
    Ato.Efeito.ATMOSFERA_LEIS_ROBOS_LIVROS: "core/imersivo_leis_robos_livros.html",
    Ato.Efeito.ATMOSFERA_PLACAR: "core/imersivo_placar.html",
    Ato.Efeito.ATMOSFERA_QUASE_PRESENTE: "core/imersivo_quase_presente.html",
    Ato.Efeito.ATMOSFERA_HUB: "core/imersivo_hub.html",
}


# Era do narrador (0 1920, 1 1960, 2 1980, 3 1990, 4 2000, 5 2010, 6 2020) por post.
# Posts fora da tabela ficam na era 6 (creme Stargate).
ERA_NARRADOR = {
    "a-maquina-fria": 1,
    "efeitos-maquina-fria-provisorio": 1,
    "o-medo-da-guerra-das-maquinas": 2,
    "escolhas-da-maquina": 5,
    "o-que-e-ser-humano": 3,
    "a-ia-afetiva": 5,
    "leis-robos-e-livros": 0,
    "o-placar": 6,
}


def home(request):
    """Abertura do dia (STAR-184) sobre o portal das séries (STAR-58)."""
    episodios = Episodio.objects.filter(
        publicado=True, post__publicado=True
    ).select_related("post", "serie")
    series = Serie.objects.filter(
        Exists(episodios.filter(serie=OuterRef("pk"))), publicado=True
    ).select_related("hub")
    series = series.prefetch_related(
        Prefetch("episodios", queryset=episodios, to_attr="episodios_publicados")
    )
    series = list(series)
    for serie in series:
        # A abertura da série (número 0) não entra na conta dos episódios.
        serie.n_episodios = sum(1 for e in serie.episodios_publicados if e.numero > 0)
        serie.percurso_publico = episodios_disponiveis(
            serie, serie.episodios_publicados
        )
    return render(
        request,
        "core/portal.html",
        {
            "series": series,
            "primeira_serie": next(
                (s for s in series if s.hub and s.hub.publicado), None
            ),
            "abertura": montar_abertura(),
        },
    )


def series(request):
    """/series/ não tem página própria: o índice das séries é a seção
    «As séries do Stargate» do portal (301, para quem apaga o caminho de um
    episódio)."""
    return redirect(reverse("core:home") + "#series", permanent=True)


def saude(request):
    return JsonResponse({"status": "ok"})


@require_GET
def versao(request):
    return JsonResponse(
        {
            "build_sha": os.environ.get("EON_BUILD_SHA", "").strip()
            or os.environ.get("BUILD_SHA", "").strip()
            or "desconhecido"
        }
    )


def robots(request):
    """robots.txt com o sitemap em URL absoluta, montada a partir do pedido."""
    linhas = [
        "User-agent: *",
        "Disallow: /admin/",
        "Disallow: /lab/",
        f"Sitemap: {request.build_absolute_uri(reverse('sitemap'))}",
    ]
    return HttpResponse("\n".join(linhas) + "\n", content_type="text/plain")


@require_GET
def favicon(request):
    """/favicon.ico (pedido automático dos browsers) → o ícone estático."""
    return redirect(static("favicon.ico"), permanent=True)


def lab_spike(request):
    """Página de prova do STAR-19: WebGL, Rive e diagrama ao scroll (laboratório)."""
    return render(request, "core/lab_spike.html")


def lab_sonda_um(request):
    """Prova do STAR-187: a sonda Hera para mexer (laboratório)."""
    return render(request, "core/lab_sonda_um.html")


@require_GET
def lab_sonda_dois(request):
    # A bancada é autônoma e não precisa do menu carregado do banco.
    return HttpResponse(render_to_string("core/lab_sonda_dois.html"))


def _midia(post, serie, episodio):
    """Mídia embutida da página: vídeo/áudio do episódio, ou trailer no hub."""
    if episodio is not None and episodio.tem_midia:
        return {
            "titulo": episodio.titulo or post.titulo,
            "video": episodio.video,
            "video_url": episodio.video_url,
            "vertical": episodio.video_vertical,
            "poster": episodio.poster,
            "audio": episodio.audio,
            "audio_ogg": episodio.audio_ogg,
            "legenda": episodio.legenda,
            "transcricao": episodio.transcricao,
        }
    if serie is not None and serie.hub_id == post.id and serie.trailer:
        return {
            "titulo": f"Trailer — {serie.titulo}",
            "video": serie.trailer,
            "poster": serie.trailer_poster,
            "legenda": serie.trailer_legenda,
        }
    return None


def _renderizar_post(request, post, serie=None, episodio=None, meta=None):
    """Post imersivo: atos em dados, efeitos pelo motor JS."""
    atos = list(post.atos.all())
    episodios = (
        list(serie.episodios.select_related("serie", "post").order_by("numero"))
        if serie
        else []
    )
    publicos = episodios_disponiveis(serie, episodios) if serie else []
    urls = {e.slug: e.get_absolute_url() for e in publicos}
    lista = []
    comecar = None
    for e in episodios:
        if e.numero == 0:
            continue
        url = urls.get(e.slug) if e.post_id else None
        lista.append(
            {
                "numero": e.numero,
                "titulo": e.titulo or (e.post.titulo if e.post_id else e.slug),
                "slug": e.slug,
                "url": url,
            }
        )
        if e.numero == 1:
            comecar = url
    for a in atos:
        a.urls_episodios = urls
        a.episodios_serie = lista
        a.comecar_url = comecar
    contexto = {
        "post": post,
        "atos": atos,
        "serie": serie,
        "n_posts": len(lista),
        "episodio": episodio,
        "percurso": percurso(serie, episodios, episodio) if serie else None,
        "midia": _midia(post, serie, episodio),
        "libs": libs_opcionais(),
        "narrador_era": ERA_NARRADOR.get(post.slug, 6),
        "seo": meta,
    }
    efeito = next((a.efeito for a in atos if a.efeito in TEMPLATES_ATMOSFERA), None)
    if efeito == Ato.Efeito.ATMOSFERA_PLACAR:
        contexto.update(_contexto_placar(request))
    elif efeito == Ato.Efeito.ATMOSFERA_HUB:
        urls_hub = destinos_hub(serie)
        contexto["urls_hub"] = urls_hub
        contexto["placar_url"] = urls_hub.get("o-placar", "")
    return render(
        request, TEMPLATES_ATMOSFERA.get(efeito, "core/imersivo.html"), contexto
    )


def _contexto_placar(request):
    """Obras, médias reais dos leitores e estado do voto para a página do placar."""
    # Garante o cookie csrftoken: o JS envia o voto com o cabeçalho X-CSRFToken.
    get_token(request)
    logado = request.user.is_authenticated
    meus = {}
    if logado:
        meus = {
            v.obra: [v.proximidade, v.preocupacao]
            for v in VotoPlacar.objects.filter(utilizador=request.user)
        }
    obras = placar.obras()
    medias = placar.medias()
    return {
        "placar": obras,
        "placar_dados": {
            "obras": obras,
            "medias": medias,
            "meus": meus,
            "logado": logado,
            "voto_url": reverse("core:placar_voto"),
        },
        "placar_logado": logado,
        "placar_total_votos": sum(m["n"] for m in medias.values()),
    }


def _ler_voto(request):
    """Lê (obra, proximidade, preocupacao) do corpo (JSON ou form); None se inválido."""
    if request.content_type == "application/json":
        try:
            bruto = json.loads(request.body or b"{}")
        except ValueError:
            return None
        if not isinstance(bruto, dict):
            return None
    else:
        bruto = request.POST
    obra = bruto.get("obra")
    if not isinstance(obra, str) or placar.obra(obra) is None:
        return None
    notas = []
    for chave in ("proximidade", "preocupacao"):
        v = bruto.get(chave)
        if isinstance(v, bool):
            return None
        if isinstance(v, str) and v.isascii() and v.isdigit():
            v = int(v)
        if not isinstance(v, int) or not 0 <= v <= 5:
            return None
        notas.append(v)
    return obra, notas[0], notas[1]


@exige_tecto("voto")
def _gravar_voto(request, obra, proximidade, preocupacao):
    VotoPlacar.objects.update_or_create(
        utilizador=request.user,
        obra=obra,
        defaults={"proximidade": proximidade, "preocupacao": preocupacao},
    )
    return JsonResponse(
        {"obra": obra, "voto": [proximidade, preocupacao], **placar.media_da_obra(obra)}
    )


@require_POST
def placar_voto(request):
    """Voto do leitor numa obra do placar (STAR-48), com o tecto diário «voto».

    O pedido é validado ANTES de gastar o tecto: obra desconhecida ou nota fora de
    0..5 dá 400 e não consome nada. O anónimo recebe 401 (decidido no tecto) e o
    tecto esgotado 429. Votar de novo na mesma obra atualiza o voto, sem linha nova.
    """
    voto = _ler_voto(request)
    if voto is None and request.user.is_authenticated:
        return JsonResponse({"erro": "voto inválido"}, status=400)
    if voto is None:
        return JsonResponse({"erro": "login"}, status=401)
    return _gravar_voto(request, *voto)


def imersivo(request, slug):
    """Rota antiga: 301 para a rota da série; sem série, serve o post (legado)."""
    post = get_object_or_404(PostImersivo.publicados(), slug=slug)
    serie_hub = Serie.objects.filter(publicado=True, hub=post).first()
    if serie_hub is not None:
        return redirect(serie_hub.get_absolute_url(), permanent=True)
    episodio = (
        Episodio.objects.filter(post=post, publicado=True, serie__publicado=True)
        .select_related("serie")
        .first()
    )
    if episodio is not None:
        return redirect(episodio.get_absolute_url(), permanent=True)
    return _renderizar_post(request, post)


def serie(request, serie):
    """Página da série: renderiza o hub (STAR-40)."""
    obj = get_object_or_404(Serie.objects.filter(publicado=True), slug=serie)
    if obj.hub is None or not obj.hub.publicado:
        raise Http404("Série sem página.")
    ep0 = Episodio.objects.filter(serie=obj, post=obj.hub, publicado=True).first()
    return _renderizar_post(request, obj.hub, obj, ep0, seo.da_serie(request, obj))


def episodio(request, serie, episodio):
    """Episódio da série: renderiza o post imersivo ligado."""
    obj = get_object_or_404(
        Episodio.objects.select_related("serie", "post"),
        serie__slug=serie,
        serie__publicado=True,
        slug=episodio,
        publicado=True,
    )
    if obj.post is None or not obj.post.publicado:
        raise Http404("Episódio sem conteúdo.")
    if obj.post_id == obj.serie.hub_id:
        return redirect(obj.serie.get_absolute_url(), permanent=True)
    meta = seo.do_episodio(request, obj)
    return _renderizar_post(request, obj.post, obj.serie, obj, meta)


def museu(request):
    from .models import GrafoMuseu, Serie
    from .servicos.museu import apresentar

    todas_series = list(
        Serie.objects.filter(publicado=True)
        .prefetch_related("episodios__post")
        .order_by("ordem", "titulo")
    )
    grafos = list(
        GrafoMuseu.objects.filter(serie__publicado=True)
        .select_related("serie")
        .order_by("serie__titulo")
    )
    apresentados = [apresentar(g.serie, g.dados) for g in grafos]
    pacote_por_slug = {pacote["grafo"]["serie"]: pacote for pacote in apresentados}
    series_json = []
    for serie_obj in todas_series:
        pacote = pacote_por_slug.get(serie_obj.slug)
        serie_json = (
            pacote["series"][0]
            if pacote
            else {
                "slug": serie_obj.slug,
                "titulo": serie_obj.titulo,
                "resumo": serie_obj.resumo,
                "mock": False,
                "episodios": [
                    {
                        "numero": ep.numero,
                        "titulo": ep.titulo or ep.slug,
                        "url": ep.get_absolute_url()
                        if ep.publicado and ep.post and ep.post.publicado
                        else "",
                    }
                    for ep in serie_obj.episodios.all()
                    if ep.publicado and ep.numero > 0
                ],
            }
        )
        series_json.append(serie_json)
    dados = {
        "series": series_json,
        "noticias": [],
        "grafo": None,
    }
    if len(apresentados) == 1:
        dados["grafo"] = apresentados[0]["grafo"]
    elif apresentados:
        combinados = []
        salas = []
        visitas = []
        por_serie = {}
        for pacote in apresentados:
            grafo = pacote["grafo"]
            slug = grafo["serie"]
            prefixo = f"{slug}:"
            ids = {str(n["id"]): f"{prefixo}{n['id']}" for n in grafo["nos"]}
            for no in grafo["nos"]:
                no["id"] = ids[str(no["id"])]
                no["serie"] = slug
                no["ligacoes"] = {
                    t: ids.get(str(destino)) if destino is not None else None
                    for t, destino in no["ligacoes"].items()
                }
                no["sala"] = prefixo + no["sala"]
                for escolha in no.get("escolhas", []):
                    destino = escolha["destino"]
                    escolha["destino"] = ids.get(str(destino), destino)
                if no.get("dialogo"):
                    for resposta in no["dialogo"].get("respostas", []):
                        resposta["vai"] = ids.get(str(resposta["vai"]), resposta["vai"])
                combinados.append(no)
            for sala in grafo["salas"]:
                sala["id"] = prefixo + sala["id"]
                salas.append(sala)
            for visita in grafo["visitas"]:
                visita["passos"] = [ids[str(p)] for p in visita["passos"]]
                visitas.append(visita)
            por_serie[slug] = {
                "entrada": ids[str(grafo["entrada"])],
                "ids": list(ids.values()),
            }
        dados["grafo"] = {
            "serie": "",
            "series": por_serie,
            "nos": combinados,
            "salas": salas,
            "visitas": visitas,
        }
    return render(
        request,
        "core/museu.html",
        {
            "dados": dados,
            "nos": dados["grafo"]["nos"] if dados["grafo"] else [],
            "series": todas_series,
        },
    )


def museu_video(request, serie, bloco):
    from django.http import JsonResponse
    from django.shortcuts import get_object_or_404

    from .models import GrafoMuseu
    from .servicos.imagetools import ImageToolsErro, consultar_video

    grafo = get_object_or_404(GrafoMuseu, serie__slug=serie, serie__publicado=True)
    no = next((n for n in grafo.dados["blocos"] if n["id"] == bloco), {})
    try:
        url = consultar_video(no.get("video_imagetools_uuid", ""))
    except ImageToolsErro:
        resposta = JsonResponse(
            {"erro": "Vídeo indisponível no momento. Continue pelo texto."}, status=503
        )
    else:
        resposta = JsonResponse({"url": url})
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_GET
def museu_audio(request, serie, bloco, tipo):
    from django.http import JsonResponse

    from .models import GrafoMuseu
    from .servicos.imagetools import ImageToolsErro, consultar_audio

    def resposta_audio(dados, status):
        resposta = JsonResponse(dados, status=status)
        resposta["Cache-Control"] = "no-store"
        return resposta

    if tipo not in ("narracao", "som"):
        return resposta_audio({"erro": "Áudio indisponível."}, 404)
    grafo = GrafoMuseu.objects.filter(serie__slug=serie, serie__publicado=True).first()
    if not grafo:
        return resposta_audio({"erro": "Áudio indisponível."}, 404)
    no = next((n for n in grafo.dados["blocos"] if n.get("id") == bloco), None)
    uuid = no.get(f"{tipo}_imagetools_uuid") if no else None
    if not uuid:
        return resposta_audio({"erro": "Áudio indisponível."}, 404)
    try:
        url = consultar_audio(uuid)
    except ImageToolsErro:
        return resposta_audio(
            {"erro": "Áudio indisponível no momento. Continue pelo texto."}, 503
        )
    return resposta_audio({"url": url}, 200)
