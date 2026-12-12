from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class MigracaoNoticiasMembrosTests(TransactionTestCase):
    def test_preserva_publicados_e_restringe_rascunhos(self):
        anterior = [("noticias", "0010_artigo_verificado_por")]
        atual = [("noticias", "0011_artigo_visibilidade")]
        executor = MigrationExecutor(connection)
        executor.migrate(anterior)
        apps = executor.loader.project_state(anterior).apps
        autor = apps.get_model("noticias", "Autor").objects.create(
            nome="Autora", slug="autora"
        )
        artigo = apps.get_model("noticias", "Artigo")
        artigo.objects.create(
            titulo="Público", slug="publico", autor=autor, estado="publicado"
        )
        artigo.objects.create(
            titulo="Privado", slug="privado", autor=autor, estado="rascunho"
        )
        executor = MigrationExecutor(connection)
        executor.migrate(atual)
        artigo = executor.loader.project_state(atual).apps.get_model(
            "noticias", "Artigo"
        )
        self.assertEqual(artigo.objects.get(slug="publico").visibilidade, "publico")
        self.assertEqual(artigo.objects.get(slug="privado").visibilidade, "membros")
