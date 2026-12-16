"""STAR-98: conteúdo, navegação e filtro sem dependência de JS ou mídia externa."""

import json
import posixpath
import re
from collections import Counter
from html import unescape
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.utils.html import strip_tags

from core import candidatos
from core.management.commands.carregar_demo import FIXTURES
from core.models import Ato, Episodio, PostImersivo, Serie
from scripts.exportar_candidatas_star98 import markdown

SLUGS = tuple(candidatos.CANDIDATOS)


class Elementos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elementos = []

    def handle_starttag(self, tag, attrs):
        self.elementos.append((tag, dict(attrs)))

    handle_startendtag = handle_starttag


def inventario(html):
    """Teto estático conservador: HTML, CSS/JS diretos e todos os fonts do CSS.

    Não é medição de rede. Os dois efeitos visíveis do motor também entram;
    Rive/wasm após interação ficam fora deste orçamento inicial, como no motor.
    """
    parser = Elementos()
    parser.feed(html)
    pendentes = set()
    for tag, attrs in parser.elementos:
        if tag == "link" or (tag == "script" and "src" in attrs):
            url = attrs.get("href", attrs.get("src", ""))
            if url.startswith(settings.STATIC_URL):
                pendentes.add(unquote(urlsplit(url).path[len(settings.STATIC_URL) :]))
    pendentes.update(
        {
            "js/imersivo/efeitos/atmosfera-vida.js",
            "js/imersivo/efeitos/rive-narrador.js",
        }
    )
    tamanhos = {}
    raiz = Path(settings.BASE_DIR) / "static"
    while pendentes:
        nome = pendentes.pop()
        if nome in tamanhos:
            continue
        arquivo = raiz / nome
        tamanhos[nome] = arquivo.stat().st_size
        if arquivo.suffix == ".css":
            for url in re.findall(r"url\(['\"]?([^)'\"]+)", arquivo.read_text()):
                if not urlsplit(url).scheme and not url.startswith("data:"):
                    pendentes.add(
                        posixpath.normpath(posixpath.join(posixpath.dirname(nome), url))
                    )
    return {
        "html": len(html.encode()),
        "arquivos": tamanhos,
        "total": len(html.encode()) + sum(tamanhos.values()),
    }


class CandidatasTests(TestCase):
    fixtures = [*FIXTURES, "candidatas_star98"]

    def habilitar_so_no_teste(self, slug):
        PostImersivo.objects.filter(slug__in=SLUGS).update(publicado=False)
        Episodio.objects.filter(numero=9).delete()
        post = PostImersivo.objects.get(slug=slug)
        post.publicado = True
        post.save(update_fields=["publicado"])
        return Episodio.objects.create(
            serie=Serie.objects.get(slug="ia-na-ficcao"),
            numero=9,
            slug=slug,
            titulo=post.titulo,
            post=post,
            publicado=True,
        )

    def test_fixture_tem_so_a_escolhida_em_rascunho_sem_episodio(self):
        self.assertEqual(SLUGS, ("maquinas-e-a-vida",))
        self.assertEqual(PostImersivo.objects.filter(slug__in=SLUGS).count(), 1)
        for slug in ("uma-pergunta-antes-da-ordem", "aprender-a-viver-junto"):
            self.assertIsNone(candidatos.obter(slug))
            self.assertFalse(PostImersivo.objects.filter(slug=slug).exists())
            self.assertEqual(self.client.get(f"/imersivo/{slug}/").status_code, 404)
        self.assertFalse(PostImersivo.publicados().filter(slug__in=SLUGS).exists())
        self.assertFalse(Episodio.objects.filter(post__slug__in=SLUGS).exists())
        self.assertNotIn("candidatas_star98", FIXTURES)
        self.assertEqual(Episodio.objects.count(), 9)  # hub zero + oito públicos
        for slug in SLUGS:
            ato = Ato.objects.get(post__slug=slug)
            ato.full_clean()
            self.assertEqual(ato.efeito, "atmosfera:vida")
            self.assertEqual(ato.reduzido, "estatico")

    def test_carga_da_escolhida_e_idempotente_sem_publicar(self):
        ids = list(
            PostImersivo.objects.filter(slug__in=SLUGS).values_list("pk", flat=True)
        )
        call_command("loaddata", "candidatas_star98", verbosity=0, stdout=StringIO())
        self.assertEqual(
            list(
                PostImersivo.objects.filter(slug__in=SLUGS).values_list("pk", flat=True)
            ),
            ids,
        )
        self.assertFalse(PostImersivo.publicados().filter(slug__in=SLUGS).exists())
        self.assertFalse(Episodio.objects.filter(post__slug__in=SLUGS).exists())

    def test_padrao_404_sem_descoberta_publica(self):
        for slug in SLUGS:
            with self.subTest(slug=slug):
                self.assertEqual(self.client.get(f"/imersivo/{slug}/").status_code, 404)
                self.assertEqual(
                    self.client.get(f"/series/ia-na-ficcao/{slug}/").status_code, 404
                )
        for url in (
            "/",
            "/series/ia-na-ficcao/",
            "/noticias/",
            "/museu/",
            "/sitemap.xml",
        ):
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 200)
            for slug in SLUGS:
                dados = candidatos.obter(slug)
                self.assertNotContains(resposta, dados["titulo"])
                self.assertNotContains(resposta, slug)
        hub = self.client.get("/series/ia-na-ficcao/")
        self.assertContains(hub, "Série · 8 posts")
        self.assertContains(hub, 'data-post="', count=8)
        for url in ("/feed/", "/rss/", "/atom/"):
            self.assertEqual(
                self.client.get(url).status_code, 404
            )  # não há feed no projeto

    def test_escolhida_renderiza_so_na_base_descartavel(self):
        for slug in SLUGS:
            with self.subTest(slug=slug):
                ep = self.habilitar_so_no_teste(slug)
                resposta = self.client.get(ep.get_absolute_url())
                self.assertEqual(resposta.status_code, 200)
                self.assertTemplateUsed(resposta, "core/imersivo_vida.html")
                self.assertRedirects(
                    self.client.get(f"/imersivo/{slug}/"),
                    ep.get_absolute_url(),
                    status_code=301,
                )
                texto = unescape(strip_tags(resposta.content.decode()))
                dados = candidatos.obter(slug)
                for trecho in [
                    dados["titulo"],
                    dados["lead"],
                    dados["nota"],
                    *dados["hero"],
                    *dados["fecho"],
                ]:
                    self.assertIn(trecho, texto)
                for ato in dados["atos"]:
                    for trecho in [
                        ato["titulo"],
                        ato["pergunta"],
                        ato["principio"],
                        *ato["paragrafos"],
                    ]:
                        self.assertIn(trecho, texto)
                self.assertContains(resposta, 'class="vd-ato"', count=3)
                self.assertContains(resposta, "Princípio editorial proposto", count=3)
                self.assertContains(resposta, 'data-reduzido="estatico"')

    def test_publicacao_de_post_episodio_e_serie_continua_exigida(self):
        for slug in SLUGS:
            ep = self.habilitar_so_no_teste(slug)
            for modelo, filtro in (
                (PostImersivo, {"slug": slug}),
                (Episodio, {"pk": ep.pk}),
                (Serie, {"pk": ep.serie_id}),
            ):
                with self.subTest(slug=slug, modelo=modelo):
                    modelo.objects.filter(**filtro).update(publicado=False)
                    self.assertEqual(
                        self.client.get(ep.get_absolute_url()).status_code, 404
                    )
                    modelo.objects.filter(**filtro).update(publicado=True)

    def test_fontes_cartoes_chips_e_ancoras_da_escolhida(self):
        for slug in SLUGS:
            with self.subTest(slug=slug):
                ep = self.habilitar_so_no_teste(slug)
                html = self.client.get(ep.get_absolute_url()).content.decode()
                parser = Elementos()
                parser.feed(html)
                radios = [
                    a
                    for tag, a in parser.elementos
                    if tag == "input" and a.get("type") == "radio"
                ]
                self.assertEqual(len(radios), 4)
                self.assertEqual({a["name"] for a in radios}, {"vd-caminho"})
                self.assertEqual(
                    [a["id"] for a in radios if "checked" in a], ["vd-todos"]
                )
                labels = {
                    a["for"]
                    for tag, a in parser.elementos
                    if tag == "label" and "for" in a
                }
                self.assertLessEqual({a["id"] for a in radios}, labels)
                ids = [a["id"] for _, a in parser.elementos if "id" in a]
                self.assertEqual(len(ids), len(set(ids)))
                cartoes = [
                    a
                    for tag, a in parser.elementos
                    if tag == "article" and "data-caminho" in a
                ]
                self.assertEqual(
                    Counter(a["data-caminho"] for a in cartoes),
                    Counter(["1", "2", "3"]),
                )
                links = {a["href"] for tag, a in parser.elementos if tag == "a"}
                dados = candidatos.obter(slug)
                fontes = [
                    *dados.get("fontes_hero", []),
                    *[f for ato in dados["atos"] for f in ato["fontes"]],
                ]
                self.assertTrue(fontes)
                for fonte in fontes:
                    self.assertIn(fonte["url"], links)
                    self.assertTrue(fonte["data"])
                for href in links:
                    if href.startswith("#"):
                        self.assertIn(href[1:], ids)
                self.assertNotIn("aria-live=", html)

    def test_filtro_css_tem_fallback_e_so_esconde_cartoes(self):
        css = (Path(settings.BASE_DIR) / "static/css/atmosfera-vida.css").read_text()
        self.assertIn(".vd-chips{display:none", css)
        self.assertIn("@supports selector(:has(*))", css)
        for indice in range(1, 4):
            self.assertIn(
                f".vd-mapa:has(#vd-escolha-{indice}:checked) "
                f'.vd-cartao:not([data-caminho="{indice}"])',
                css,
            )
        ocultos = re.findall(r"([^{}]+)\{[^{}]*display:none[^{}]*\}", css)
        self.assertTrue(ocultos)
        self.assertTrue(
            all(
                "vd-ato" not in seletor and "vd-fonte" not in seletor
                for seletor in ocultos
            )
        )
        self.assertIn("@media(prefers-reduced-motion:reduce)", css)

    def test_quadros_configurados_distinguem_animaveis_e_fixos(self):
        ep = self.habilitar_so_no_teste(SLUGS[0])
        quadro = {
            "arquivo": "testes/quadro-ficticio.webp",
            "alt": "Descrição do quadro fictício",
            "largura": 1200,
            "altura": 800,
            "animavel": True,
        }
        dados = {
            **candidatos.obter(SLUGS[0]),
            "imagens": {
                "capa": quadro,
                "reparar": quadro,
                "cooperar": quadro,
                "escutar": quadro,
                "fecho": {**quadro, "animavel": False},
            },
        }
        with patch("core.candidatos.obter", return_value=dados):
            resposta = self.client.get(ep.get_absolute_url())
        self.assertContains(resposta, 'alt="Descrição do quadro fictício"', count=5)
        for rotulo in ("Muda", "Chave", "Confluência", "Bancada"):
            self.assertContains(resposta, f"a animar: {rotulo}")
        self.assertContains(resposta, 'class="vd-cena vd-cena-animavel"', count=4)
        self.assertContains(resposta, 'class="vd-cena"', count=1)
        self.assertContains(resposta, 'id="vd-pausa"', count=1)

    def test_whitelist_nao_abre_caminho_arbitrario(self):
        with patch("pathlib.Path.read_text") as ler:
            for slug in ("../segredo", "/outro/caminho", "nao-candidato"):
                self.assertIsNone(candidatos.obter(slug))
            ler.assert_not_called()
        post = PostImersivo.objects.create(
            slug="nao-candidato", titulo="Outro", publicado=True
        )
        Ato.objects.create(post=post, ordem=1, titulo="Outro", efeito="atmosfera:vida")
        self.assertEqual(self.client.get(f"/imersivo/{post.slug}/").status_code, 404)

    def test_json_editorial_nao_e_tratado_como_html_seguro(self):
        ep = self.habilitar_so_no_teste(SLUGS[0])
        dados = {
            **candidatos.obter(SLUGS[0]),
            "hero": ['<script>alert("exemplo")</script>'],
        }
        with patch("core.candidatos.obter", return_value=dados):
            resposta = self.client.get(ep.get_absolute_url())
        self.assertContains(resposta, "&lt;script&gt;")
        self.assertNotContains(resposta, '<script>alert("exemplo")</script>')

    def test_markdown_exporta_o_mesmo_conteudo_integral(self):
        for slug in SLUGS:
            dados = candidatos.obter(slug)
            texto = markdown(dados)
            self.assertIn("**DRAFT", texto)
            self.assertIn("Não publicado", texto)
            for trecho in [dados["titulo"], *dados["hero"], *dados["fecho"]]:
                self.assertIn(trecho, texto)
            for ato in dados["atos"]:
                for trecho in ato["paragrafos"]:
                    self.assertIn(trecho, texto)
                self.assertIn(ato["pergunta"], texto)
                for fonte in ato["fontes"]:
                    self.assertIn(fonte["url"], texto)
            self.assertNotIn(f"/series/ia-na-ficcao/{slug}/", texto)

    def test_parametros_desconhecidos_reprovam(self):
        for slug in SLUGS:
            ato = Ato.objects.get(post__slug=slug)
            ato.parametros = {"fixar": True}
            with self.assertRaises(ValidationError):
                ato.full_clean()

    def test_recursos_estaticos_da_escolhida_abaixo_1_5_mb(self):
        for slug in SLUGS:
            with self.subTest(slug=slug):
                ep = self.habilitar_so_no_teste(slug)
                html = self.client.get(ep.get_absolute_url()).content.decode()
                parser = Elementos()
                parser.feed(html)
                for tag, attrs in parser.elementos:
                    if tag in {"script", "img", "audio", "video", "iframe"}:
                        self.assertFalse(urlsplit(attrs.get("src", "")).scheme)
                self.assertNotIn("autoplay", html)
                recursos = inventario(html)
                self.assertLessEqual(recursos["total"], 1_500_000)
                self.assertIn("css/atmosfera-vida.css", recursos["arquivos"])
                self.assertNotIn("lab/vendor/rive-2.35.0.wasm", recursos["arquivos"])
                print(
                    "STAR-98 "
                    + slug
                    + " inventário estático: "
                    + json.dumps(recursos, ensure_ascii=False)
                )
