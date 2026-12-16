from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class MigracaoMembrosTests(TransactionTestCase):
    migrate_from = [
        ("core", "0017_grafomuseu"),
        ("noticias", "0010_artigo_verificado_por"),
    ]
    migrate_to = [
        ("core", "0018_episodio_visibilidade_grafomuseu_visibilidade_and_more"),
        ("noticias", "0011_artigo_visibilidade"),
    ]

    def test_preserva_apenas_publicados(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        apps = executor.loader.project_state(self.migrate_from).apps
        Autor = apps.get_model("noticias", "Autor")
        Artigo = apps.get_model("noticias", "Artigo")
        Post = apps.get_model("core", "PostImersivo")
        autor = Autor.objects.create(nome="IA fictícia", slug="ia-ficticia")
        Artigo.objects.create(
            titulo="Publicada", slug="pub", autor=autor, estado="publicado"
        )
        Artigo.objects.create(
            titulo="Rascunho", slug="ras", autor=autor, estado="rascunho"
        )
        Post.objects.create(titulo="Publicada", slug="pub", publicado=True)
        Post.objects.create(titulo="Rascunho", slug="ras", publicado=False)
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        apps = executor.loader.project_state(self.migrate_to).apps
        for modelo in (
            apps.get_model("noticias", "Artigo"),
            apps.get_model("core", "PostImersivo"),
        ):
            self.assertEqual(modelo.objects.get(slug="pub").visibilidade, "publico")
            self.assertEqual(modelo.objects.get(slug="ras").visibilidade, "membros")
