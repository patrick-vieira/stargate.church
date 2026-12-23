"""Orçamento de consultas e atributos de carregamento nas notícias (STAR-79).

Cada vista tem um número exato de consultas com a fixture de demonstração; o teste
«duplicado» cria outro tanto de artigos (com temas, fontes e autor) e mostra que o
número não sobe (sem N+1).
"""

import re

from django.test import TestCase

from noticias.models import Artigo, NumeroDestaque, Tema

from .util import criar_fonte

FIXTURES = ["stargate_demo"]

# Consultas por página com a fixture (inclui o menu de temas do cabeçalho).
CONSULTAS_HOME = 10  # +1: existe número ativo? (link do rodapé, STAR-140)
CONSULTAS_TEMA = 7  # inclui o noindex (STAR-128) e +1 do link do rodapé (STAR-140)
CONSULTAS_ARTIGO = 9  # +1: link do rodapé (STAR-140); +1: revisões (STAR-150)


def duplicar_artigos():
    """Uma cópia publicada de cada artigo, com os mesmos temas e mais fontes."""
    for artigo in list(Artigo.objects.all()):
        temas, fontes = list(artigo.temas.all()), list(artigo.fontes.all())
        artigo.pk = None
        artigo.slug = f"{artigo.slug}-copia"
        artigo.destaque = False
        artigo.save()
        artigo.temas.set(temas)
        artigo.fontes.set([*fontes, criar_fonte()])
    for numero in list(NumeroDestaque.objects.all()):
        numero.pk = None
        numero.save()


class OrcamentoConsultasTests(TestCase):
    fixtures = FIXTURES

    def setUp(self):
        self.tema = Tema.objects.get(slug="clima")
        self.artigo = Artigo.objects.filter(
            estado=Artigo.Estado.PUBLICADO, temas=self.tema
        ).first()

    def _consultas(self, url, esperado):
        with self.assertNumQueries(esperado):
            resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)

    def test_home(self):
        self._consultas("/noticias/", CONSULTAS_HOME)

    def test_home_sem_n_mais_1(self):
        duplicar_artigos()
        self._consultas("/noticias/", CONSULTAS_HOME)

    def test_tema(self):
        self._consultas(f"/tema/{self.tema.slug}/", CONSULTAS_TEMA)

    def test_tema_sem_n_mais_1(self):
        antes = Artigo.objects.filter(temas=self.tema).count()
        duplicar_artigos()
        self.assertEqual(Artigo.objects.filter(temas=self.tema).count(), 2 * antes)
        self._consultas(f"/tema/{self.tema.slug}/", CONSULTAS_TEMA)

    def test_artigo(self):
        self._consultas(self.artigo.get_absolute_url(), CONSULTAS_ARTIGO)

    def test_artigo_sem_n_mais_1(self):
        duplicar_artigos()
        self._consultas(self.artigo.get_absolute_url(), CONSULTAS_ARTIGO)


def _imagens(html):
    return re.findall(r"<img\b[^>]*>", html)


class AtributosCarregamentoTests(TestCase):
    fixtures = FIXTURES

    def setUp(self):
        for artigo in Artigo.objects.all():
            artigo.imagem_url = f"https://exemplo.org/{artigo.slug}.jpg"
            artigo.save(update_fields=["imagem_url"])

    def _imagem_de(self, imagens, artigo):
        return next(i for i in imagens if f"/{artigo.slug}.jpg" in i)

    def _confere(self, url, principal):
        imagens = _imagens(self.client.get(url).content.decode())
        self.assertGreater(len(imagens), 1)
        for img in imagens:
            self.assertIn('decoding="async"', img)
        destaque = self._imagem_de(imagens, principal)
        self.assertNotIn("loading=", destaque)
        outras = [i for i in imagens if i != destaque]
        self.assertTrue(outras)
        for img in outras:
            self.assertIn('loading="lazy"', img)

    def test_home_manchete_sem_lazy_e_cartoes_lazy(self):
        from noticias import servicos

        self._confere("/noticias/", servicos.manchete())

    def test_artigo_imagem_principal_sem_lazy_e_relacionados_lazy(self):
        artigo = Artigo.objects.filter(estado=Artigo.Estado.PUBLICADO).first()
        self._confere(artigo.get_absolute_url(), artigo)

    def test_tema_cartoes_lazy(self):
        imagens = _imagens(self.client.get("/tema/clima/").content.decode())
        self.assertTrue(imagens)
        for img in imagens:
            self.assertIn('loading="lazy"', img)
            self.assertIn('decoding="async"', img)
