import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management import BaseCommand, CommandError
from django.db import transaction

from core.management.commands.importar_grafo import associar_audio, serie_do_grafo
from core.models import GrafoMuseu, Serie
from core.servicos.museu import PREFIXO_RASCUNHO, validar_para_importar


def tem_fontes(dados):
    """Uma sala só se publica com pelo menos uma fonte num dos blocos."""
    return any(
        isinstance(bloco.get("fontes"), list) and bloco["fontes"]
        for bloco in dados["blocos"]
    )


class Command(BaseCommand):
    help = (
        "Importa repetidamente as seis séries do museu. Séries novas com fontes "
        "entram publicadas; as que já existem mantêm o estado do admin."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--publicar",
            action="store_true",
            help=(
                "Publica também as séries que já existiam (só as que têm fontes), "
                "por cima do estado escolhido no admin."
            ),
        )
        parser.add_argument(
            "--manifesto-audio",
            action="append",
            default=[],
            metavar="SLUG=CAMINHO",
            help="Manifesto de áudio de uma série; informe uma vez para cada série.",
        )

    def handle(self, *args, **options):
        pasta = Path(__file__).resolve().parents[2] / "dados" / "grafos"
        ficheiros = sorted(pasta.glob("*.grafo.json"))
        if len(ficheiros) != 6:
            raise CommandError("Esperados seis grafos editoriais.")

        manifestos = {}
        for argumento in options["manifesto_audio"]:
            slug, separador, caminho = argumento.partition("=")
            if not separador or not slug or not caminho or slug in manifestos:
                raise CommandError(
                    "Informe cada manifesto como SLUG=CAMINHO, sem repetição."
                )
            manifestos[slug] = Path(caminho)

        importacoes = []
        for ficheiro in ficheiros:
            try:
                dados = validar_para_importar(
                    json.loads(ficheiro.read_text(encoding="utf-8"))
                )
            except (OSError, ValueError, ValidationError) as exc:
                raise CommandError(
                    f"Grafo inválido em {ficheiro.name}: {exc}"
                ) from None
            importacoes.append((ficheiro, dados))

        slugs = [dados["serie"] for _, dados in importacoes]
        if len(set(slugs)) != 6:
            raise CommandError("Os seis grafos precisam ter séries distintas.")
        if manifestos and set(manifestos) != set(slugs):
            raise CommandError(
                "Informe exatamente um manifesto para cada uma das seis séries."
            )

        # Validar o lote completo antes de abrir a transação ou gravar qualquer série.
        for ficheiro, dados in importacoes:
            if not manifestos:
                break
            try:
                manifesto = json.loads(
                    manifestos[dados["serie"]].read_text(encoding="utf-8")
                )
                associar_audio(dados, manifesto)
            except (OSError, ValueError, ValidationError) as exc:
                raise CommandError(
                    f"Manifesto inválido para {dados['serie']} ({ficheiro.name}): {exc}"
                ) from None

        publicadas, rascunhos = [], []
        with transaction.atomic():
            for _, dados in importacoes:
                slug = dados["serie"]
                # Série que já existe (ou o seu rascunho 'mock-' a renomear): o
                # estado escolhido no admin manda, salvo com --publicar.
                nova = not Serie.objects.filter(
                    slug__in=[slug, PREFIXO_RASCUNHO + slug]
                ).exists()
                serie = serie_do_grafo(dados)
                GrafoMuseu.objects.update_or_create(
                    serie=serie, defaults={"dados": dados}
                )
                if not tem_fontes(dados):
                    rascunhos.append(slug)
                elif (nova or options["publicar"]) and not serie.publicado:
                    serie.publicado = True
                    serie.save(update_fields=["publicado"])
                    publicadas.append(slug)

        quantidade = GrafoMuseu.objects.filter(serie__slug__in=slugs).count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seis séries do museu importadas; publicadas agora: {len(publicadas)}."
            )
        )
        if not options["publicar"]:
            self.stdout.write(
                "As séries que já existiam mantêm a publicação escolhida no admin "
                "(use --publicar para publicar todas as que têm fontes)."
            )
        if rascunhos:
            self.stdout.write(
                "Sem fontes, ficam como rascunho: " + ", ".join(rascunhos) + "."
            )
        self.stdout.write(f"Grafos disponíveis: {quantidade}.")
