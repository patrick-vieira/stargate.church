import json
import uuid
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import GrafoMuseu, Serie
from core.servicos.museu import (
    PREFIXO_RASCUNHO,
    SALAS_MUSEU,
    contem_rascunho,
    slug_base,
    validar_para_importar,
)

# Comparados por slug_base: aceita 'planeta-b' e o antigo 'mock-planeta-b'.
SERIES_COM_AUDIO = SALAS_MUSEU | {"energia-sem-fim"}


def serie_do_grafo(dados):
    """Série onde o grafo é gravado (chamar dentro de uma transação).

    Se o grafo real chega sem o prefixo 'mock-' e só existe a série antiga
    'mock-<slug>', essa série é renomeada no lugar: mantém id, ordem,
    publicação, episódios e grafo; só o slug (e as URLs /museu/<slug>/…) muda.
    Um título herdado do rascunho («[MOCK] …») é trocado pelo do 1.º bloco.
    """
    slug = dados["serie"]
    titulo = dados["blocos"][0]["titulo"][:200]
    series = Serie.objects.select_for_update()
    serie = series.filter(slug=slug).first()
    if serie is None and not slug.startswith(PREFIXO_RASCUNHO):
        serie = series.filter(slug=PREFIXO_RASCUNHO + slug).first()
        if serie is not None:
            serie.slug = slug
    if serie is None:
        return Serie.objects.create(slug=slug, titulo=titulo)
    grafo = GrafoMuseu.objects.select_for_update().filter(serie=serie).first()
    if serie.visibilidade == "publico" or (grafo and grafo.visibilidade == "publico"):
        raise CommandError(
            "Série ou grafo público. Importe com outro slug para membros."
        )
    if contem_rascunho(serie.titulo) and not contem_rascunho(titulo):
        serie.titulo = titulo
    serie.save()
    return serie


class Command(BaseCommand):
    help = "Valida e importa um grafo editorial atomicamente, sem publicar a série."

    def add_arguments(self, parser):
        parser.add_argument("ficheiro")
        parser.add_argument(
            "--manifesto-audio",
            help="Manifesto externo com UUIDs de narração e som ambiente por bloco.",
        )

    def handle(self, *args, **options):
        try:
            dados = validar_para_importar(
                json.loads(Path(options["ficheiro"]).read_text(encoding="utf-8"))
            )
            if options.get("manifesto_audio"):
                dados = associar_audio(
                    dados,
                    json.loads(
                        Path(options["manifesto_audio"]).read_text(encoding="utf-8")
                    ),
                )
        except (OSError, ValueError, ValidationError) as exc:
            raise CommandError("Grafo inválido: " + str(exc)) from None
        with transaction.atomic():
            serie = serie_do_grafo(dados)
            GrafoMuseu.objects.update_or_create(serie=serie, defaults={"dados": dados})
        self.stdout.write(
            self.style.SUCCESS("Grafo importado; publicação da série preservada.")
        )


def associar_audio(dados, manifesto):
    """Valida o manifesto completo antes de associar apenas UUIDs ao grafo."""
    esperado = {str(numero) for numero in range(1, 25)}
    if (
        slug_base(str(dados.get("serie"))) not in SERIES_COM_AUDIO
        or not isinstance(manifesto, dict)
        or set(manifesto) != esperado
    ):
        raise ValidationError("Manifesto de áudio incompatível com a série.")
    por_numero = {bloco["numero"]: bloco for bloco in dados["blocos"]}
    if set(por_numero) != set(range(1, 25)) or any(
        por_numero[numero]["id"] != numero for numero in range(1, 25)
    ):
        raise ValidationError("A série precisa ter os 24 IDs editoriais coerentes.")
    vistos = set()
    associa = {}
    for numero in range(1, 25):
        entrada = manifesto[str(numero)]
        if not isinstance(entrada, dict):
            raise ValidationError("Entrada de áudio inválida.")
        uuids = {}
        for tipo in ("narracao", "som"):
            try:
                valor = str(uuid.UUID(entrada[f"{tipo}_uuid"]))
            except (KeyError, ValueError, TypeError, AttributeError):
                raise ValidationError("UUID de áudio inválido.") from None
            if valor in vistos:
                raise ValidationError("UUIDs de áudio repetidos.")
            vistos.add(valor)
            uuids[f"{tipo}_imagetools_uuid"] = valor
        associa[numero] = uuids
    for numero, bloco in por_numero.items():
        bloco.update(associa[numero])
    return dados
