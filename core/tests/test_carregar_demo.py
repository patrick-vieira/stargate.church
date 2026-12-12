from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from core.management.commands.carregar_demo import FIXTURES
from core.models import Episodio, PostImersivo, Serie
from noticias.models import Artigo

# Slugs dos episódios 0–9 (os mesmos do scripts/predeploy_star67.py).
EPISODIOS = [
    "a-serie",
    "a-maquina-fria",
    "o-medo-da-guerra-das-maquinas",
    "o-que-e-ser-humano",
    "a-ia-afetiva",
    "leis-robos-e-livros",
    "escolhas-da-maquina",
    "o-quase-presente",
    "o-placar",
    "maquinas-e-a-vida",
]


class CarregarDemoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Duas vezes: a segunda não pode duplicar nada.
        call_command("carregar_demo", stdout=StringIO(), verbosity=0)
        cls.contagens = cls._contar()
        call_command("carregar_demo", stdout=StringIO(), verbosity=0)

    @staticmethod
    def _contar():
        return (
            Serie.objects.count(),
            Episodio.objects.count(),
            PostImersivo.objects.count(),
            Artigo.objects.count(),
        )

    def test_ordem_noticias_primeiro_serie_por_ultimo(self):
        self.assertEqual(FIXTURES[0], "stargate_demo")
        self.assertEqual(FIXTURES[-1], "serie_ia_na_ficcao")

    def test_idempotente(self):
        self.assertEqual(self._contar(), self.contagens)

    def test_uma_serie_dez_episodios(self):
        self.assertEqual(Serie.objects.count(), 1)
        self.assertEqual(Episodio.objects.count(), 10)
        serie = Serie.objects.get(slug="ia-na-ficcao")
        self.assertEqual(
            list(serie.episodios.values_list("numero", flat=True)), list(range(10))
        )
        self.assertTrue(Artigo.objects.exists())

    def test_rotas_200(self):
        artigo = Artigo.objects.order_by("pk").first()
        rotas = [
            "/",
            "/noticias/",
            "/series/ia-na-ficcao/",
            f"/artigo/{artigo.slug}/",
        ]
        # o ep. 0 (a-serie) é o próprio hub: 301 para a página da série
        rotas += [f"/series/ia-na-ficcao/{s}/" for s in EPISODIOS[1:]]
        for rota in rotas:
            with self.subTest(rota=rota):
                self.assertEqual(self.client.get(rota).status_code, 200)

    def test_episodio_zero_redireciona_para_o_hub(self):
        r = self.client.get(f"/series/ia-na-ficcao/{EPISODIOS[0]}/")
        self.assertEqual(r.status_code, 301)
