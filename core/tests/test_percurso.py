"""Navegação pública da série sem progresso presumido."""

from django.test import TestCase
from django.urls import reverse

from core.models import Episodio, PostImersivo, Serie
from core.tests.test_series import FIXTURES


class PercursoTests(TestCase):
    fixtures = FIXTURES

    @classmethod
    def setUpTestData(cls):
        for modelo in (Serie, Episodio, PostImersivo):
            modelo.objects.filter(publicado=True).update(visibilidade="publico")

    def test_portal_e_mapa_convidam_a_comecar_em_ordem(self):
        url = reverse("core:episodio", args=["ia-na-ficcao", "a-maquina-fria"])
        portal = self.client.get(reverse("core:home"))
        self.assertContains(portal, f'href="{url}">Começar')
        self.assertContains(portal, 'aria-label="Episódios de A IA na ficção"')
        hub = self.client.get(reverse("core:serie", args=["ia-na-ficcao"]))
        self.assertContains(hub, f'href="{url}">Começar pelo episódio 1')
        self.assertContains(hub, "Mapa dos episódios")
        self.assertNotContains(hub, "Continuar")

    def test_anterior_proximo_e_atual_somente_publicados(self):
        anterior = Episodio.objects.get(serie__slug="ia-na-ficcao", numero=1)
        atual = Episodio.objects.get(serie__slug="ia-na-ficcao", numero=2)
        proximo = Episodio.objects.get(serie__slug="ia-na-ficcao", numero=3)
        resposta = self.client.get(atual.get_absolute_url())
        self.assertContains(
            resposta, f'href="{anterior.get_absolute_url()}">← Anterior'
        )
        self.assertContains(resposta, f'href="{proximo.get_absolute_url()}">Próximo →')
        self.assertContains(
            resposta, f'href="{atual.get_absolute_url()}" aria-current="page"'
        )
        self.assertContains(resposta, f'href="{reverse("core:home")}">Portal')
        anterior.publicado = False
        anterior.save(update_fields=["publicado"])
        PostImersivo.objects.filter(pk=proximo.post_id).update(publicado=False)
        resposta = self.client.get(atual.get_absolute_url())
        nav = (
            resposta.content.decode()
            .split('aria-label="Percurso da série"', 1)[1]
            .split("</nav>", 1)[0]
        )
        self.assertNotIn(anterior.get_absolute_url(), nav)
        self.assertNotIn(proximo.get_absolute_url(), nav)
        self.assertNotIn("← Anterior", nav)
        self.assertIn("Próximo →", nav)

    def test_primeiro_ultimo_e_primeiro_disponivel(self):
        episodios = list(
            Episodio.objects.filter(
                serie__slug="ia-na-ficcao",
                numero__gt=0,
                publicado=True,
                post__publicado=True,
            ).order_by("numero")
        )
        primeiro, ultimo = episodios[0], episodios[-1]
        nav = (
            self.client.get(primeiro.get_absolute_url())
            .content.decode()
            .split('aria-label="Percurso da série"', 1)[1]
            .split("</nav>", 1)[0]
        )
        self.assertNotIn("← Anterior", nav)
        nav = (
            self.client.get(ultimo.get_absolute_url())
            .content.decode()
            .split('aria-label="Percurso da série"', 1)[1]
            .split("</nav>", 1)[0]
        )
        self.assertNotIn("Próximo →", nav)
        primeiro.publicado = False
        primeiro.save(update_fields=["publicado"])
        hub = self.client.get(reverse("core:serie", args=["ia-na-ficcao"]))
        self.assertContains(
            hub,
            f'href="{episodios[1].get_absolute_url()}">Começar pelo episódio '
            f"{episodios[1].numero}",
        )

    def test_sem_episodios_publicaveis_nao_oferece_destino(self):
        Episodio.objects.filter(serie__slug="ia-na-ficcao", numero__gt=0).update(
            publicado=False
        )
        portal = self.client.get(reverse("core:home"))
        self.assertNotContains(portal, "Começar →")
        hub = self.client.get(reverse("core:serie", args=["ia-na-ficcao"]))
        self.assertNotContains(hub, 'aria-label="Percurso da série"')
