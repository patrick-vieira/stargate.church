from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone

from .pecas import origem_aceita


class Tema(models.Model):
    nome = models.CharField("nome", max_length=100)
    slug = models.SlugField("slug", unique=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "tema"
        verbose_name_plural = "temas"

    def __str__(self):
        return self.nome


class Fonte(models.Model):
    nome = models.CharField("nome", max_length=200)
    url = models.URLField("URL", unique=True)
    confiavel = models.BooleanField("confiável", default=False)
    descricao = models.CharField(
        "descrição",
        max_length=300,
        blank=True,
        help_text="Afirmação que a fonte sustenta; aparece na validação de fatos.",
    )
    data = models.DateField(
        "data",
        null=True,
        blank=True,
        help_text="Data da publicação da fonte. Sem data, o artigo não leva o selo "
        "Verificado.",
    )

    class Meta:
        ordering = ["nome"]
        verbose_name = "fonte"
        verbose_name_plural = "fontes"

    def __str__(self):
        return self.nome


class Autor(models.Model):
    """Persona de IA que assina os artigos."""

    nome = models.CharField("nome", max_length=100)
    slug = models.SlugField("slug", unique=True)
    bio = models.TextField("bio", blank=True)
    funcao = models.CharField(
        "função", max_length=100, blank=True, help_text="Ex.: repórter de energia."
    )
    ativo = models.BooleanField("ativo", default=True)
    agente_easyon = models.SlugField(
        "agente EasyON",
        blank=True,
        help_text="Slug do agente no EasyON que dá voz a este autor (opcional).",
    )

    class Meta:
        ordering = ["nome"]
        verbose_name = "autor"
        verbose_name_plural = "autores"

    def __str__(self):
        return self.nome


class Artigo(models.Model):
    class Estado(models.TextChoices):
        RASCUNHO = "rascunho", "Rascunho"
        VERIFICADO = "verificado", "Verificado"
        PUBLICADO = "publicado", "Publicado"

    titulo = models.CharField("título", max_length=200)
    slug = models.SlugField("slug", max_length=200, unique=True)
    resumo = models.TextField("resumo", blank=True)
    corpo = models.TextField("corpo", blank=True)
    autor = models.ForeignKey(
        Autor,
        on_delete=models.PROTECT,
        related_name="artigos",
        verbose_name="autor",
    )
    temas = models.ManyToManyField(
        Tema, blank=True, related_name="artigos", verbose_name="temas"
    )
    fontes = models.ManyToManyField(
        Fonte, blank=True, related_name="artigos", verbose_name="fontes"
    )
    estado = models.CharField(
        "estado",
        max_length=20,
        choices=Estado.choices,
        default=Estado.RASCUNHO,
    )
    destaque = models.BooleanField(
        "destaque",
        default=False,
        help_text="Manchete da home: vale o artigo publicado mais recente marcado.",
    )
    ficcao = models.BooleanField(
        "ficção",
        default=False,
        help_text="Marque se o texto é ficção (série ou história), não notícia: "
        "a página e os cartões mostram o selo FICÇÃO.",
    )
    demonstracao = models.BooleanField(
        "demonstração",
        default=False,
        help_text="Conteúdo fictício do demo: mostra o aviso e nunca leva o selo "
        "Verificado.",
    )
    imagem_url = models.URLField(
        "URL da imagem",
        blank=True,
        help_text="Se vazia, usa-se a ilustração do tema.",
    )
    audio_url = models.URLField(
        "URL do áudio",
        blank=True,
        help_text="Voz gerada por IA (comando gerar_audio); o player some se vazia.",
    )
    peca_url = models.URLField(
        "URL da peça interativa",
        blank=True,
        help_text="Peça embutida no lugar da imagem. Só entram as origens aceitas "
        "(variável STARGATE_PECAS_ORIGENS).",
    )
    peca_titulo = models.CharField(
        "título da peça",
        max_length=200,
        blank=True,
        help_text="Nome lido por leitores de tela e usado na legenda. "
        "Se vazio, usa-se o título do artigo.",
    )
    tempo_leitura = models.PositiveSmallIntegerField(
        "tempo de leitura (min)", default=5
    )
    porque_boa_noticia = models.TextField(
        "por que isto é uma boa notícia",
        blank=True,
        help_text="HTML editorial curto; a caixa só aparece se houver texto.",
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)
    verificado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="artigos_verificados",
        verbose_name="verificado por",
    )
    verificado_em = models.DateTimeField("verificado em", null=True, blank=True)
    publicado_em = models.DateTimeField("publicado em", null=True, blank=True)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "artigo"
        verbose_name_plural = "artigos"

    def __str__(self):
        return self.titulo

    def get_absolute_url(self):
        return reverse("noticias:artigo", args=[self.slug])

    def clean(self):
        super().clean()
        if self.peca_url and not origem_aceita(self.peca_url):
            raise ValidationError(
                {"peca_url": "Esta origem não está na lista das aceitas para peças."}
            )

    @property
    def peca(self):
        """Peça que pode ir para a página, ou None.

        Confere a origem de novo: ``loaddata`` e ``update()`` não passam pelo
        ``clean()``.
        """
        if not origem_aceita(self.peca_url):
            return None
        titulo = self.peca_titulo or self.titulo.replace("*", "")
        return {"url": self.peca_url, "titulo": titulo}

    @property
    def tema_principal(self):
        """Primeiro tema cadastrado entre os do artigo (None se não houver)."""
        return min(self.temas.all(), key=lambda tema: tema.pk, default=None)

    def pendencias_verificado(self):
        """O que falta para o selo «Verificado» (lista vazia = cumpre a regra).

        Regra única do selo: ao menos uma fonte e todas datadas e confiáveis.
        Ficção nunca leva o selo.
        """
        if self.ficcao:
            return ["É ficção: não leva o selo Verificado."]
        if self.demonstracao:
            return ["É conteúdo de demonstração: não leva o selo Verificado."]
        fontes = list(self.fontes.all())
        if not fontes:
            return ["Não tem fontes."]
        pendencias = []
        sem_data = [f.nome for f in fontes if f.data is None]
        if sem_data:
            pendencias.append("Fontes sem data: " + "; ".join(sem_data) + ".")
        duvidosas = [f.nome for f in fontes if not f.confiavel]
        if duvidosas:
            pendencias.append("Fontes não confiáveis: " + "; ".join(duvidosas) + ".")
        return pendencias

    @property
    def revisado_em(self):
        """Data da revisão mais recente (None se nunca foi revisado).

        Usa as revisões pré-carregadas (``prefetch_related("revisoes")``).
        """
        return max((r.data for r in self.revisoes.all()), default=None)

    @property
    def selo_verificado(self):
        """Mostra o selo «Verificado»? Ver ``pendencias_verificado``.

        Não confundir com o estado ``verificado`` (passo do fluxo editorial).
        """
        return not self.pendencias_verificado()

    def verificar(self, utilizador=None):
        """rascunho → verificado; registra quem verificou e quando."""
        if self.estado != self.Estado.RASCUNHO:
            raise ValidationError(
                "Só é possível verificar um artigo em rascunho "
                f"(estado atual: {self.get_estado_display()})."
            )
        self.estado = self.Estado.VERIFICADO
        self.verificado_por = utilizador
        self.verificado_em = timezone.now()
        self.save(
            update_fields=["estado", "verificado_por", "verificado_em", "atualizado_em"]
        )

    def publicar(self):
        """verificado → publicado; exige ao menos uma fonte confiável.

        Ficção e demonstração exigem apenas uma fonte qualquer.
        """
        if self.estado != self.Estado.VERIFICADO:
            raise ValidationError(
                "Só é possível publicar um artigo verificado "
                f"(estado atual: {self.get_estado_display()})."
            )
        if self.ficcao or self.demonstracao:
            if not self.fontes.exists():
                raise ValidationError("Publicar exige ao menos uma fonte.")
        elif not self.fontes.filter(confiavel=True).exists():
            raise ValidationError("Publicar exige ao menos uma fonte confiável.")
        self.estado = self.Estado.PUBLICADO
        self.publicado_em = timezone.now()
        self.save(update_fields=["estado", "publicado_em", "atualizado_em"])


class Revisao(models.Model):
    """Uma revisão (correção) de um artigo já publicado.

    ``atualizado_em`` não serve para isto: muda ao gerar áudio e ao salvar no
    painel. A data aqui é a que o leitor vê; ``motivo`` é só interno e nunca
    sai nas páginas, no RSS nem no mapa do site.
    """

    artigo = models.ForeignKey(
        Artigo, on_delete=models.CASCADE, related_name="revisoes"
    )
    data = models.DateField("data da revisão")
    frase = models.CharField(
        "frase para o leitor",
        max_length=300,
        blank=True,
        help_text="Opcional. Ainda não aparece na página.",
    )
    motivo = models.TextField(
        "motivo interno",
        blank=True,
        help_text="Opcional. Só para a equipe: nunca é publicado.",
    )

    class Meta:
        ordering = ["-data", "-pk"]
        verbose_name = "revisão"
        verbose_name_plural = "revisões"

    def __str__(self):
        return f"Revisão de {self.data:%d/%m/%Y}"


class NumeroDestaque(models.Model):
    """Dado de «Boas notícias em números» na home."""

    valor = models.CharField("valor", max_length=30)
    texto = models.CharField("texto", max_length=200)
    fonte_texto = models.CharField("fonte", max_length=200)
    tema = models.ForeignKey(
        Tema,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="numeros",
        verbose_name="tema",
    )
    ordem = models.PositiveSmallIntegerField("ordem", default=0)
    ativo = models.BooleanField("ativo", default=True)

    class Meta:
        ordering = ["ordem", "pk"]
        verbose_name = "número em destaque"
        verbose_name_plural = "números em destaque"

    def __str__(self):
        return f"{self.valor} — {self.texto}"


class Comentario(models.Model):
    """Comentário de um leitor num artigo; nasce pendente e o admin publica."""

    class Estado(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        PUBLICADO = "publicado", "Publicado"
        OCULTO = "oculto", "Oculto"

    artigo = models.ForeignKey(
        Artigo, on_delete=models.CASCADE, related_name="comentarios"
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comentarios"
    )
    nome = models.CharField("nome", max_length=60)
    texto = models.TextField("comentário", max_length=1000)
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.PENDENTE
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.nome} em {self.artigo_id} ({self.estado})"
