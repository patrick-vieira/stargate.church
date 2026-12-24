# ruff: noqa: E501
# (legendas e alts do catálogo são texto editorial, em uma linha cada)
"""Artes internas das matérias (STAR-146): figuras que explicam um trecho.

Como as capas de `arte.py`, nada é gravado no artigo. A figura é encaixada na
hora de montar a página, logo depois do bloco inteiro (parágrafo, lista…) que
contém a frase de entrada. Se a frase não existir no corpo, ou existir mais de
uma vez, a figura não aparece e a página continua inteira. Não há consulta nova
ao banco.

Como acrescentar uma arte:
- de código (SVG): ponha `<slug>-<n>-largo.svg` e `<slug>-<n>-estreito.svg` em
  `static/img/internas/` e inclua uma linha em ARTES_INTERNAS;
- gerada: ponha `<slug>-<n>.webp` (3:2) na mesma pasta e inclua uma linha com
  `gerada=Medida(largura, altura)`; a legenda ganha «Ilustração gerada por IA»;
- cena que responde ao toque: uma classe própria com o mesmo contrato
  (`CenaLetra`, em `cena_letra.py`);
- tirar do ar: apague a linha.

`ancoras` aceita várias frases: vale a primeira que aparecer uma única vez.
Assim, quando um texto muda, basta somar a frase nova à lista.
"""

import re
from dataclasses import dataclass
from html import unescape

from django.templatetags.static import static
from django.utils.html import format_html

from .arte import LEGENDA_ARTE_IA
from .cena_letra import CenaLetra

PASTA_INTERNAS = "img/internas"
# A versão larga entra a partir desta largura de tela, em px.
LARGURA_VERSAO_LARGA = 640


@dataclass(frozen=True)
class Medida:
    largura: int
    altura: int


@dataclass(frozen=True)
class ArteInterna:
    slug: str
    n: int
    ancoras: tuple
    legenda: str
    alt: str
    # De código: duas versões em SVG. Gerada: uma imagem em `gerada`.
    largo: Medida | None = None
    estreito: Medida | None = None
    gerada: Medida | None = None

    @property
    def chave(self):
        return f"{self.slug}-{self.n}"

    def caminhos(self):
        """Arquivos estáticos que a arte usa (para conferir que existem)."""
        if self.gerada:
            return [f"{PASTA_INTERNAS}/{self.chave}.webp"]
        return [f"{PASTA_INTERNAS}/{self.chave}-{v}.svg" for v in ("largo", "estreito")]

    def html(self):
        if self.gerada:
            medida = self.gerada
            imagem = format_html(
                '<img src="{}" width="{}" height="{}" alt="{}" loading="lazy" decoding="async">',
                static(self.caminhos()[0]),
                medida.largura,
                medida.altura,
                self.alt,
            )
            legenda = f"{self.legenda} {LEGENDA_ARTE_IA}."
        else:
            largo, estreito = self.largo, self.estreito
            imagem = format_html(
                '<picture><source media="(min-width: {}px)" srcset="{}" width="{}" height="{}">'
                '<img src="{}" width="{}" height="{}" alt="{}" loading="lazy" decoding="async">'
                "</picture>",
                LARGURA_VERSAO_LARGA,
                static(f"{PASTA_INTERNAS}/{self.chave}-largo.svg"),
                largo.largura,
                largo.altura,
                static(f"{PASTA_INTERNAS}/{self.chave}-estreito.svg"),
                estreito.largura,
                estreito.altura,
                self.alt,
            )
            legenda = self.legenda
        return format_html(
            '<figure class="sg-interna" data-interna="{}">{}'
            '<figcaption class="sg-legenda">{}</figcaption></figure>',
            self.chave,
            imagem,
            legenda,
        )


ARTES_INTERNAS = (
    # STAR-184: a cena «a letra trocada», que não é imagem (ver cena_letra.py).
    CenaLetra(
        slug="alphagenome-2-le-o-dna-celula-a-celula",
        n=3,
        ancoras=("a acessibilidade da cromatina e a metilação do DNA.",),
    ),
    ArteInterna(
        slug="europa-clipper-passa-rente-a-terra-a-caminho-de-jupiter",
        n=1,
        ancoras=("A Europa Clipper tem cerca de 6.000 kg.",),
        legenda="Marte freou a sonda, a Terra a acelerou; da Terra a Júpiter são 40 meses. Tempo em escala; planetas e distâncias, fora de escala. Fonte: NASA.",
        alt="Linha do tempo: Marte em março de 2025, Terra em 3 de dezembro de 2026 e Júpiter em abril de 2030. São 21 meses entre os dois primeiros e 40 até o último.",
        largo=Medida(960, 520),
        estreito=Medida(360, 600),
    ),
    ArteInterna(
        slug="alphagenome-2-le-o-dna-celula-a-celula",
        n=2,
        # O desenho mostra o total de 6.346; só entra quando a notícia trouxer essa frase.
        ancoras=("informa o total: 6.346 associações",),
        legenda="Parcela das 6.346 associações causais entre variante e gene que cada modelo identificou no teste TenK10K, com 90% de precisão. As colunas seguem além do desenho, até 100%. Teste da própria DeepMind.",
        alt="Duas colunas: 16% para o modelo anterior ajustado, 30% para o AlphaGenome 2, de 6.346 associações causais. O topo aberto indica que 100% fica fora do desenho.",
        largo=Medida(960, 540),
        estreito=Medida(360, 470),
    ),
    ArteInterna(
        slug="bepicolombo-entra-em-orbita-de-mercurio",
        n=1,
        ancoras=("a última delas foi concluída em 7 de dezembro.",),
        legenda="A queima de 21 de novembro alcançou cerca de 77% da mudança de velocidade planejada, e a volta ficou em 75 horas, não em 58; manobras seguintes mudaram a órbita. Cada bloco tem sua própria escala. Fonte: ESA.",
        alt="Duas medidas: a frenagem chegou a cerca de 77% do planejado; a volta em Mercúrio, prevista em 58 horas, ficou em 75, pouco mais de três dias.",
        largo=Medida(960, 540),
        estreito=Medida(360, 400),
    ),
    ArteInterna(
        slug="renovaveis-abastecem-62-por-cento-do-consumo-em-portugal",
        n=1,
        ancoras=(
            "O consumo subiu 3% (2,5% com correção de temperatura e dias úteis).",
        ),
        legenda="Consumo de eletricidade em Portugal, janeiro a outubro de 2026. O fio dourado cerca os 62% renováveis. Fonte: REN.",
        alt="Cem quadrados: 22 de água, 22 de vento, 13 de sol e 5 de biomassa, cercados por um fio dourado; fora dele, 14 de gás natural e 24 de importação.",
        largo=Medida(960, 560),
        estreito=Medida(360, 620),
    ),
    ArteInterna(
        slug="renovaveis-abastecem-62-por-cento-do-consumo-em-portugal",
        n=2,
        ancoras=("o saldo de trocas com o exterior, 40%.",),
        legenda="Índices de produtibilidade em outubro de 2026: a linha dourada é a média histórica de cada fonte. Não mostram quanto cada uma produziu. Fonte: REN.",
        alt="Três colunas contra uma linha de média igual a 1: água, 0,58; vento, 0,61; sol, 1,05, a única que passa da linha.",
        largo=Medida(960, 540),
        estreito=Medida(360, 430),
    ),
    ArteInterna(
        slug="mapa-mundial-dos-tipos-de-floresta-a-10-metros",
        n=2,
        ancoras=("usando as representações do AlphaEarth Foundations.",),
        legenda="Acerto geral e desempenho por categoria (F1, que combina erros e omissões), segundo os autores. Fonte: Scientific Data.",
        alt="Acerto geral de 90%. Em outra medida, o F1, por categoria: outro uso do solo, 96; primária, 83; regeneração natural, 73; plantação florestal, 67; culturas arbóreas e agroflorestas, 62; plantada, 58.",
        largo=Medida(960, 600),
        estreito=Medida(360, 590),
    ),
    ArteInterna(
        slug="primeira-terapia-genetica-para-sindrome-de-sanfilippo-tipo-a",
        n=2,
        ancoras=(
            "A faixa dos 2 aos 5 anos é aquela em que a função foi medida, não a idade de aplicação.",
        ),
        legenda="Quem foi comparado na análise principal. Cada círculo é uma criança; a linha separa grupos que vieram de estudos diferentes. Fontes: bula e FDA.",
        alt="Dois grupos separados por uma linha: 17 crianças tratadas, no estudo da terapia, e 27 não tratadas, de dois estudos externos.",
        largo=Medida(960, 520),
        estreito=Medida(360, 610),
    ),
    ArteInterna(
        slug="hera-chega-aos-asteroides-didymos-e-dimorphos",
        n=1,
        ancoras=("em intervalos alternados de três e de quatro dias.",),
        legenda="Tamanhos e distâncias em escala, com asteroides simplificados em círculos; sondas, fora de escala. Hera: posição em dezembro de 2026. CubeSats: distâncias planejadas para 2027. Fonte: ESA.",
        alt="Régua de distâncias: Didymos, de 730 m, e Dimorphos, de 151 m, a cerca de 1 km um do outro; Juventas a 2 km e Milani a 3,3 km, planejados; a Hera entre 13 e 25 km.",
        largo=Medida(960, 640),
        estreito=Medida(360, 800),
    ),
    ArteInterna(
        slug="nasa-abre-modelo-de-ia-bridgerna-para-pesquisa-medica",
        n=2,
        ancoras=(
            "Walter Alvarado, cientista do Centro de Pesquisa Ames da NASA e criador do BridgeRNA",
        ),
        legenda="Previsão de sobrevivência: tipos de câncer em que o BridgeRNA superou os dois métodos comparados, um deles ou nenhum. Teste da própria NASA. Os números 13 e 11 são conta nossa, a partir dos dados da NASA.",
        alt="Trinta e dois quadrados: em 8 tipos de câncer o modelo superou os dois métodos; em 13, um deles; em 11, nenhum.",
        largo=Medida(960, 560),
        estreito=Medida(360, 470),
    ),
    ArteInterna(
        slug="lhcb-indicios-decaimento-um-em-dez-bilhoes",
        n=1,
        ancoras=("ele não se confirmou com os dados coletados até 2018.",),
        legenda="Quanto o sinal se destaca, em desvios-padrão. A régua não mede probabilidade: cada passo pesa muito mais que o anterior. Fonte: CERN.",
        alt="Régua de 0 a 5 sigma: 3,0 com os dados de 2024 e 2025; 3,2 somando 2011 a 2018. O indício começa em 3; a observação, em 5.",
        largo=Medida(960, 480),
        estreito=Medida(360, 560),
    ),
    ArteInterna(
        slug="dragonfly-ganha-olhos-para-explorar-tita",
        n=1,
        ancoras=(
            "Um gerador de imagens microscópicas vai registrar grãos de areia de tamanho milimétrico.",
        ),
        legenda="Para onde olham as sete câmeras científicas, em planta. Só o ângulo de 90 graus é medida; posições e demais aberturas são ilustrativas. Fonte: NASA.",
        alt="Planta da aeronave: à frente, uma câmera de 90 graus e outra de ângulo médio; uma de cada lado; duas voltadas para baixo; uma microscópica.",
        largo=Medida(960, 600),
        estreito=Medida(360, 700),
    ),
)


def _por_slug():
    agrupadas = {}
    for arte in ARTES_INTERNAS:
        agrupadas.setdefault(arte.slug, []).append(arte)
    return agrupadas


_VAZIOS = frozenset(
    "area base br col embed hr img input link meta param source track wbr".split()
)
_ATOMO = re.compile(r"<[^>]*>|&(?:#\d+|#[xX][0-9a-fA-F]+|\w+);|\s+|[^<&\s]+")
_TAG = re.compile(r"<(/?)([a-zA-Z][\w:-]*)[^>]*?(/?)>")


def _texto_com_mapa(html):
    """Texto visível do HTML (espaços colapsados) e, por letra, onde ela termina no HTML."""
    letras, fins = [], []
    for achado in _ATOMO.finditer(html):
        atomo = achado.group()
        if atomo.startswith("<"):
            continue
        if atomo[0].isspace():
            texto = " "
        elif atomo.startswith("&"):
            texto = unescape(atomo).replace("\xa0", " ")
        else:
            texto = atomo
        for letra in texto:
            if letra == " " and letras and letras[-1] == " ":
                fins[-1] = achado.end()
                continue
            letras.append(letra)
            fins.append(achado.end())
    return "".join(letras), fins


def _blocos_de_cima(html):
    """(início, fim) de cada elemento de nível mais alto do corpo."""
    blocos, profundidade, inicio = [], 0, 0
    for achado in _TAG.finditer(html):
        fecha, nome, auto = achado.groups()
        if nome.lower() in _VAZIOS or auto:
            continue
        if fecha:
            if profundidade == 0:
                continue
            profundidade -= 1
            if profundidade == 0:
                blocos.append((inicio, achado.end()))
        else:
            if profundidade == 0:
                inicio = achado.start()
            profundidade += 1
    return blocos


def _ocorrencias(texto, frase):
    achadas, inicio = [], texto.find(frase)
    while inicio != -1 and len(achadas) < 2:
        achadas.append(inicio)
        inicio = texto.find(frase, inicio + 1)
    return achadas


def _ponto_de_entrada(arte, texto, fins, blocos):
    """Onde, no HTML, a figura entra: o fim do bloco da primeira frase única; ou None."""
    for ancora in arte.ancoras:
        frase = " ".join(ancora.replace("\xa0", " ").split())
        achadas = _ocorrencias(texto, frase) if frase else []
        if len(achadas) != 1:
            continue
        posicao = fins[achadas[0] + len(frase) - 1]
        for inicio, fim in blocos:
            if inicio < posicao <= fim:
                return fim
    return None


def inserir_artes(corpo, slug):
    """Devolve o corpo com as artes internas do `slug` nos seus pontos, sem mudar o resto."""
    artes = _por_slug().get(slug)
    if not artes or not corpo:
        return corpo
    texto, fins = _texto_com_mapa(corpo)
    blocos = _blocos_de_cima(corpo)
    pontos = []
    for arte in sorted(artes, key=lambda a: a.n):
        ponto = _ponto_de_entrada(arte, texto, fins, blocos)
        if ponto is not None:
            pontos.append((ponto, arte))
    # De trás para frente, para os pontos anteriores continuarem valendo.
    for ponto, arte in sorted(pontos, key=lambda p: p[0], reverse=True):
        corpo = corpo[:ponto] + str(arte.html()) + corpo[ponto:]
    return corpo
