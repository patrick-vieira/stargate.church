"""Extrai regras originais do primeiro ecrã, sem dependências externas."""

import argparse
import gzip
import json
import os
import re
import subprocess
import sys
from functools import cache, lru_cache
from html.parser import HTMLParser
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
HEADER = "/* gerado por scripts/css_critico.py; não editar */\n"
LIMIT = 14336


PAGES = {
    "maquina-fria": "a-maquina-fria",
    "guerra-maquinas": "o-medo-da-guerra-das-maquinas",
    "ser-humano": "o-que-e-ser-humano",
    "ia-afetiva": "a-ia-afetiva",
    "leis-robos-livros": "leis-robos-e-livros",
    "escolhas": "escolhas-da-maquina",
    "quase-presente": "o-quase-presente",
    "placar": "o-placar",
    "hub": None,
}

STYLES = ("0", "3", "5")
HOME_PAGES = {f"home-{style}": f"/?estilo={style}" for style in STYLES}
NEWS_PAGES = {
    f"{kind}-{style}": (view, args, style)
    for kind, view, args in (
        ("noticias", "noticias:home", ()),
        ("tema", "noticias:tema", ("energia",)),
        ("artigo", "noticias:artigo", ("prova-css-noticias",)),
    )
    for style in STYLES
}
COMMON_PAGES = HOME_PAGES | NEWS_PAGES


def all_pages():
    return PAGES | COMMON_PAGES


def route(slug):
    if isinstance(slug, tuple):
        from django.urls import reverse

        view, args, style = slug
        return reverse(view, args=args) + "?" + urlencode({"estilo": style})
    if slug and slug.startswith("/"):
        return slug
    return f"/series/ia-na-ficcao/{slug}/" if slug else "/series/ia-na-ficcao/"


class HeroHTML(HTMLParser):
    """Árvore renderizada: raiz, envelope anterior ao conteúdo e seção com h1."""

    def __init__(self):
        super().__init__()
        self.nodes = []
        self.stack = []

    def handle_starttag(self, tag, attrs):
        node = {
            "tag": tag,
            "attrs": dict(attrs),
            "parent": self.stack[-1] if self.stack else None,
            "children": [],
        }
        self.nodes.append(node)
        if node["parent"] is not None:
            node["parent"]["children"].append(node)
        if tag not in {
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        }:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                break

    def selection(self):
        root = next(
            (n for n in self.nodes if n["attrs"].get("id") == "principal"), None
        )
        immersive = root is not None
        if root is None:
            root = next(n for n in self.nodes if n["tag"] == "main")
        hero = self.hero(root)
        hero["critical_hero"] = True
        chosen = [n for n in self.nodes if n["tag"] in {"html", "body", "main"}]
        chosen.append(root)
        if immersive:
            for node in root["children"]:
                if any(
                    c.endswith("-conteudo")
                    for c in node["attrs"].get("class", "").split()
                ):
                    break
                chosen.extend(descendants(node, include_self=True))
        else:
            branch = hero
            while branch is not root and branch["parent"] is not None:
                for sibling in branch["parent"]["children"]:
                    if sibling is branch:
                        break
                    chosen.extend(descendants(sibling, include_self=True))
                branch = branch["parent"]
        chosen.extend(descendants(hero, include_self=True))
        for block in following_blocks(hero):
            chosen.extend(descendants(block, include_self=True))
        ancestor = hero["parent"]
        while ancestor is not None:
            chosen.append(ancestor)
            ancestor = ancestor["parent"]
        for node in self.nodes:
            classes = node["attrs"].get("class", "").split()
            if set(classes) & {"fx", "ticker", "sg-topo", "sg-cab", "nr-narrador"} or (
                not immersive and "sg-estilos" in classes
            ):
                chosen.extend(descendants(node, include_self=True))
        return list({id(n): n for n in chosen}.values())

    def hero(self, fallback):
        hero = next((n for n in self.nodes if n["tag"] == "h1"), None)
        if hero is None:
            hero = next((n for n in self.nodes if n["tag"] == "h2"), None)
        return heading_block(hero, fallback)


def heading_block(heading, fallback):
    node = heading
    while node is not None:
        if node["tag"] == "section" or any(
            name.endswith("-hero") for name in node["attrs"].get("class", "").split()
        ):
            return node
        node = node["parent"]
    return fallback


def following_blocks(hero):
    """Primeiro irmão com caixa, subindo os envelopes do hero se necessário."""
    node = hero
    while node["parent"] is not None:
        siblings = node["parent"]["children"]
        index = next(i for i, sibling in enumerate(siblings) if sibling is node)
        following = [
            sibling
            for sibling in siblings[index + 1 :]
            if sibling["tag"] not in {"script", "template", "noscript", "style", "link"}
        ]
        if following:
            blocks = following[:1]
            # No placar, a noite e o gradiente precedem o mesmo bloco de leitura.
            if "pl-noite" in blocks[0]["attrs"].get("class", "").split():
                for sibling in following[1:]:
                    blocks.append(sibling)
                    if "pl-corpo" in sibling["attrs"].get("class", "").split():
                        break
            return blocks
        node = node["parent"]
    return []


def descendants(node, include_self=False):
    if include_self:
        yield node
    for child in node["children"]:
        yield from descendants(child, include_self=True)


def ancestors(node):
    while node["parent"] is not None:
        node = node["parent"]
        yield node


@lru_cache(maxsize=1)
def rendered_pages():
    """Processo isolado: SQLite temporária e fixtures, sem tocar no BD local."""
    with TemporaryDirectory(prefix="css-critico-") as directory:
        worker = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/css_critico.py"),
                "--renderizar",
                directory,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(worker.stdout)


@cache
def selection(name):
    if name in COMMON_PAGES:
        return common_selection(name)
    parser = HeroHTML()
    parser.feed(rendered_pages()[name])
    targets = parser.selection()
    for node in parser.nodes:
        # O JS desabilita a pausa no modo reduzido; o HTML inicial não traz
        # esse atributo. Preserva também as regras desse estado no crítico.
        if node["tag"] == "button" and node["attrs"].get("id", "").endswith("-pausa"):
            node["attrs"]["disabled"] = ""
        if node["tag"] == "html":
            node["attrs"]["class"] = node["attrs"].get("class", "") + " ci-on"
        elif node["tag"] == "body":
            node["attrs"]["class"] = node["attrs"].get("class", "") + " sg-menu-aberto"
    script = ROOT / "static/js/imersivo/efeitos" / ("atmosfera-" + name + ".js")
    if script.exists():
        states = re.findall(
            r"(?:root|raiz)\.classList\.(?:add|toggle|remove)\([\"']([^\"']+)",
            script.read_text(),
        )
        for node in parser.nodes:
            if (
                node["tag"] in {"html", "body"}
                or node["attrs"].get("id") == "principal"
            ):
                node["attrs"]["class"] = (
                    node["attrs"].get("class", "") + " " + " ".join(states)
                )
                node["possible_states"] = set(states)
    return targets


def common_selection(name):
    targets = []
    for html in rendered_pages()[name]:
        parser = HeroHTML()
        parser.feed(html)
        for node in parser.nodes:
            if node["tag"] == "body":
                node["common_class_states"] = {"sg-menu-aberto"}
            if node["attrs"].get("data-luz") == "ceu":
                phases = {
                    child["attrs"]["data-f"]
                    for child in descendants(node)
                    if "data-f" in child["attrs"]
                }
                node["common_attr_states"] = {"data-fase": phases}
        targets.extend(parser.selection())
    return targets


def render_worker(directory):
    sys.path.insert(0, str(ROOT))
    from scripts.predeploy_star67 import FIXTURES, HOST, env_falso

    os.environ.update(env_falso(Path(directory)))
    import django

    django.setup()
    from io import StringIO

    from django.core.management import call_command
    from django.test import Client, override_settings

    call_command("migrate", verbosity=0, stdout=StringIO())
    call_command("loaddata", *FIXTURES, verbosity=0, stdout=StringIO())
    with override_settings(
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
            },
        }
    ):
        client = Client(HTTP_HOST=HOST, HTTP_X_FORWARDED_PROTO="https")
        result = {}
        for name, slug in (PAGES | HOME_PAGES).items():
            response = client.get(route(slug))
            if response.status_code != 200:
                raise ValueError(f"{name}: HTTP {response.status_code}")
            result[name] = (
                [response.content.decode()]
                if name in COMMON_PAGES
                else response.content.decode()
            )
        from core.models import Serie

        clean_client = Client(HTTP_HOST=HOST, HTTP_X_FORWARDED_PROTO="https")
        result["home-3"].append(clean_client.get("/").content.decode())
        Serie.objects.update(publicado=False)
        for name, url in HOME_PAGES.items():
            result[name].append(client.get(url).content.decode())
        from scripts.cenarios_css_noticias import renderizar_variantes

        result.update(renderizar_variantes(client, NEWS_PAGES, route))
        print(json.dumps(result))


def declarations(body):
    """Separa declarações sem cortar strings ou funções (como URLs data:)."""
    pattern = r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\\.|[();]"""
    start = depth = 0
    for match in re.finditer(pattern, body):
        token = match[0]
        if token == "(":
            depth += 1
        elif token == ")":
            depth -= 1
        elif token == ";" and not depth:
            if item := body[start : match.start()].strip():
                yield item
            start = match.end()
    if item := body[start:].strip():
        yield item


def compact(text):
    """Remove comentários e reduz espaços apenas fora de strings/escapes."""
    normalized = "".join(
        token
        if token.startswith(('"', "'", "\\"))
        else " "
        if token.isspace()
        else token
        for token in re.findall(
            r'/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|\\.|\s+|[^\s]', text
        )
        if not token.startswith("/*")
    ).strip()
    tokens = re.split(r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')', normalized)
    return "".join(
        part
        if i % 2
        else re.sub(r":\s+", ":", re.sub(r"\s*([{};,])\s*", r"\1", part)).replace(
            ";}", "}"
        )
        for i, part in enumerate(tokens)
    )


def rules(text):
    """Lê blocos balanceados; pontuação em strings/comentários é opaca."""
    start = 0
    depth = 0
    opening = None
    pattern = r'/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|\\.|[{};]'
    for match in re.finditer(pattern, text):
        token = match[0]
        if token == "{":
            if depth == 0:
                opening = match.start()
            depth += 1
        elif token == "}":
            depth -= 1
            if depth < 0:
                raise ValueError("Chaveta CSS inesperada")
            if depth == 0:
                yield compact(text[start:opening]), text[opening + 1 : match.start()]
                start = match.end()
        elif token == ";" and depth == 0:
            yield compact(text[start : match.start()]), None
            start = match.end()
    if depth or compact(text[start:]):
        raise ValueError("CSS incompleto")


def sources(name):
    """Ordem do documento; o import de tokens precede as regras de stargate."""
    if name in COMMON_PAGES:
        files = ["fontes", "tokens", "stargate", "luz", "transicao", "estilos"]
        if name.rsplit("-", 1)[-1] == "3":
            files.append("viagem-estrelas")
        return tuple("css/" + file + ".css" for file in files)
    files = ["fontes", "tokens", "stargate", "luz", "transicao", "estilos", "narrador"]
    if name != "placar":
        files.append("midia")
    files.append("atmosfera-" + name)
    if name != "placar":
        files.append("camadas-ia")
    return tuple("css/" + file + ".css" for file in files)


class UnsupportedSelector(ValueError):
    pass


def split_selector(text, separator=","):
    """Separa apenas fora de atributos, funções e strings."""
    parts, start, depth, quote = [], 0, 0, None
    for i, char in enumerate(text):
        if quote:
            if char == quote and (i == 0 or text[i - 1] != "\\"):
                quote = None
        elif char in "\"'":
            quote = char
        elif char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif not depth and char in separator:
            parts.append(text[start:i].strip())
            parts.append(char)
            start = i + 1
    parts.append(text[start:].strip())
    return parts


@cache
def parse_selector(selector):
    tokens = split_selector(selector.strip(), " >+~")
    compounds, combinators = [], []
    pending = None
    for token in tokens:
        if not token:
            continue
        if token in {" ", ">", "+", "~"}:
            if pending is None or token != " ":
                pending = token
        else:
            if compounds:
                combinators.append(pending or " ")
            compounds.append(parse_compound(token))
            pending = None
    if not compounds or pending not in {None, " "}:
        raise UnsupportedSelector(selector)
    return compounds, combinators


def parse_compound(text):
    tests = []
    while text:
        match = re.match(r"^(\*|[a-zA-Z_][\w-]*|[.#][\w-]+)", text)
        if match:
            tests.append(("simple", match[0]))
            text = text[match.end() :]
            continue
        if text.startswith("["):
            match = re.match(
                r"\[([\w-]+)\s*(?:(~=|\^=|\*=|\$=|=)\s*(?:\"([^\"]*)\"|'([^']*)'|([^\]\s]+)))?\s*\]",
                text,
            )
            if not match:
                raise UnsupportedSelector(text)
            tests.append(("attr", match.groups()))
            text = text[match.end() :]
            continue
        match = re.match(r"(:{1,2})([\w-]+)", text)
        if not match:
            raise UnsupportedSelector(text)
        colons, pseudo = match.groups()
        text = text[match.end() :]
        argument = None
        if text.startswith("("):
            depth, quote, end = 0, None, None
            for i, char in enumerate(text):
                if quote:
                    if char == quote:
                        quote = None
                elif char in "\"'":
                    quote = char
                elif char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                    if not depth:
                        end = i
                        break
            if end is None:
                raise UnsupportedSelector(text)
            argument, text = text[1:end], text[end + 1 :]
        if colons == "::":
            if pseudo not in {
                "before",
                "after",
                "placeholder",
                "marker",
                "selection",
            } and not pseudo.startswith("view-transition-"):
                raise UnsupportedSelector(pseudo)
        elif pseudo in {
            "hover",
            "focus",
            "focus-visible",
            "active",
            "checked",
            "target",
            "visited",
        }:
            pass
        elif pseudo in {"is", "where", "not", "has"} and argument:
            tests.append(
                (pseudo, [parse_selector(p) for p in split_selector(argument)[::2]])
            )
        elif pseudo == "nth-child" and argument and argument.strip().isdigit():
            tests.append((pseudo, int(argument)))
        elif pseudo in {"root", "first-child", "last-child"} and argument is None:
            tests.append((pseudo, None))
        else:
            raise UnsupportedSelector(pseudo)
    return tests


def matches_compound(tests, node):
    attrs = node["attrs"]
    for kind, value in tests:
        if kind == "simple":
            if value.startswith("."):
                ok = value[1:] in attrs.get("class", "").split()
            elif value.startswith("#"):
                ok = attrs.get("id") == value[1:]
            else:
                ok = value == "*" or value.lower() == node["tag"]
        elif kind == "attr":
            key, op, double, single, bare = value
            expected = next((v for v in (double, single, bare) if v is not None), "")
            actual = attrs.get(key) or ""
            ok = key in attrs and (
                not op
                or {
                    "=": actual == expected,
                    "~=": expected in actual.split(),
                    "^=": actual.startswith(expected),
                    "*=": expected in actual,
                    "$=": actual.endswith(expected),
                }[op]
            )
        elif kind in {"is", "where", "not"}:
            ok = any(matches_parsed(p, node) for p in value)
            if kind == "not":
                ok = not ok
        elif kind == "has":
            ok = any(
                matches_parsed(p, child) for p in value for child in descendants(node)
            )
        elif kind == "root":
            ok = node["parent"] is None
        else:
            siblings = node["parent"]["children"] if node["parent"] else [node]
            index = next(i for i, sibling in enumerate(siblings) if sibling is node)
            ok = index == (
                0
                if kind == "first-child"
                else len(siblings) - 1
                if kind == "last-child"
                else value - 1
            )
        if not ok:
            return False
    return True


def matches_parsed(parsed, node):
    compounds, combinators = parsed

    def visit(index, current):
        if not matches_compound(compounds[index], current):
            return False
        if index == 0:
            return True
        parent = current["parent"]
        combinator = combinators[index - 1]
        candidates = []
        if combinator == ">":
            candidates = [parent] if parent else []
        elif combinator == " ":
            while parent is not None:
                candidates.append(parent)
                parent = parent["parent"]
        elif parent:
            for sibling in parent["children"]:
                if sibling is current:
                    break
                candidates.append(sibling)
            if combinator == "+":
                candidates = candidates[-1:]
        return any(visit(index - 1, candidate) for candidate in candidates)

    return visit(len(compounds) - 1, node)


def matches(selector, node):
    return any(
        matches_parsed(parse_selector(part), node)
        for part in split_selector(selector)[::2]
    )


def matches_possible(parsed, node):
    """Avalia também a ausência dos estados, inclusive em :not(...)."""
    root = node
    while root is not None and root["attrs"].get("id") != "principal":
        root = root["parent"]
    if root is None or not root.get("possible_states"):
        return matches_common_states(parsed, node)
    original = root["attrs"].get("class", "")
    states = root["possible_states"]
    base = set(original.split()) - states
    try:
        for count in range(len(states) + 1):
            for subset in combinations(sorted(states), count):
                root["attrs"]["class"] = " ".join(sorted(base | set(subset)))
                if matches_parsed(parsed, node):
                    return True
        return False
    finally:
        root["attrs"]["class"] = original


def matches_common_states(parsed, node):
    """Estados reais nos ancestrais das páginas sem raiz imersiva."""
    dimensions = []
    current = node
    while current is not None:
        attrs = current["attrs"]
        if states := current.get("common_class_states"):
            original = attrs.get("class")
            base = set((original or "").split()) - states
            values = [
                " ".join(sorted(base | set(subset)))
                for count in range(len(states) + 1)
                for subset in combinations(sorted(states), count)
            ]
            dimensions.append((attrs, "class", original, values))
        for key, values in current.get("common_attr_states", {}).items():
            dimensions.append((attrs, key, attrs.get(key), sorted(values)))
        current = current["parent"]
    if not dimensions:
        return matches_parsed(parsed, node)
    try:
        for values in product(*(dimension[3] for dimension in dimensions)):
            for (attrs, key, _, _), value in zip(dimensions, values, strict=True):
                attrs[key] = value
            if matches_parsed(parsed, node):
                return True
        return False
    finally:
        for attrs, key, original, _ in dimensions:
            if original is None:
                attrs.pop(key, None)
            else:
                attrs[key] = original


def matching_targets(selector, name):
    # Valida toda a lista: curto-circuito não pode esconder desconhecidos.
    parsed = [parse_selector(part) for part in split_selector(selector)[::2]]
    return [n for n in selection(name) if any(matches_possible(p, n) for p in parsed)]


def selected(selector, classes, name):
    try:
        return bool(matching_targets(selector, name))
    except UnsupportedSelector:
        return True


def extract(text, classes, name, full=False, report=None, keep_keyframes=False):
    result = []
    for selector, body in rules(text):
        if body is None:
            continue
        if selector.startswith(("@media", "@supports", "@layer", "@container")):
            inner = extract(body, classes, name, full, report, keep_keyframes)
            if inner:
                result.append(selector + "{" + inner + "}")
        elif selector == "@font-face":
            continue
        elif (
            full
            or selector.startswith("@view-transition")
            or (keep_keyframes and selector.startswith("@keyframes"))
            or (not selector.startswith("@") and selected(selector, classes, name))
        ):
            try:
                if not selector.startswith("@"):
                    matching_targets(selector, name)
            except UnsupportedSelector:
                if report is not None:
                    report["nao_avaliados"].append(selector)
            if body:
                result.append(selector + "{" + compact(body) + "}")
                if report is not None:
                    report["regras"].append(selector)
    return "".join(result)


def rewrite_urls(text, source, destination=None):
    """Resolve URLs pela origem; sem destino, normaliza para /static/."""

    def replace(match):
        url = match[2]
        parts = urlsplit(url)
        if not parts.path or url.startswith("/") or parts.scheme or parts.netloc:
            return match[0]
        absolute = (source.parent / parts.path).resolve()
        path = (
            Path(os.path.relpath(absolute, destination.parent)).as_posix()
            if destination is not None
            else "/static/" + absolute.relative_to(ROOT / "static").as_posix()
        )
        return (
            "url(" + match[1] + urlunsplit(parts._replace(path=path)) + match[1] + ")"
        )

    return re.sub(r"url\(\s*(['\"]?)(.*?)\1\s*\)", replace, text, flags=re.IGNORECASE)


REPORTS = {}


def generate(name, root=ROOT):
    report = {"regras": [], "nao_avaliados": [], "cortes": []}
    chunks = []
    for source in sources(name):
        if source == "css/fontes.css":
            continue
        path = root / "static" / source
        chunks.append(
            rewrite_urls(
                extract(
                    path.read_text(),
                    None,
                    name,
                    full=source in {"css/transicao.css", "css/viagem-estrelas.css"},
                    report=report,
                    keep_keyframes=name in COMMON_PAGES,
                ),
                path,
                root / "static/css/critico" / (name + ".css"),
            )
        )
    content = "".join(chunks)
    # Expande aliases, inclusive em shorthands, sem biblioteca externa.
    variables = dict(re.findall(r"(--[\w-]+):([^;{}]+)", content))

    def resolve(value):
        for _ in range(len(variables) + 1):
            expanded = re.sub(
                r"var\((--[\w-]+)\)", lambda m: variables.get(m[1], m[0]), value
            )
            if expanded == value:
                break
            value = expanded
        return value

    font_values = [
        resolve(m[1])
        for m in re.finditer(r"(?:^|[;{])font(?:-family)?:([^;{}]+)", content)
    ]
    families = {
        family
        for value in font_values
        for family in re.findall(r"['\"]([^'\"]+)['\"]", value)
    }
    weights = set(re.findall(r"font-weight:\s*(\d+)", content)) | {"400"}
    for value in font_values:
        if weight := re.match(r"(?:italic\s+)?([1-9]00)\s", value):
            weights.add(weight[1])
    fonts = []
    for source in sources(name):
        path = root / "static" / source
        for selector, body in rules(path.read_text()):
            if selector != "@font-face":
                continue
            family = re.search(r"font-family:\s*['\"]([^'\"]+)", body)
            weight = re.search(r"font-weight:\s*([\d ]+)", body)
            if (
                family
                and family[1] in families
                and (
                    not weight
                    or any(font_weight_matches(weight[1], w) for w in weights)
                )
            ):
                font = rewrite_urls(
                    selector + "{" + compact(body) + "}",
                    path,
                    root / "static/css/critico" / (name + ".css"),
                )
                if font not in fonts:
                    fonts.append(font)
    result = HEADER + compact("".join(fonts) + content) + "\n"
    report["fontes"] = fonts
    report["bytes"] = len(result.encode())
    report["gzip"] = len(gzip.compress(result.encode(), compresslevel=9, mtime=0))
    report["excesso"] = max(0, report["gzip"] - LIMIT)
    REPORTS[name] = report
    return result


def font_rules(text):
    for selector, body in rules(text):
        if body is None:
            continue
        if selector.startswith(("@media", "@supports", "@layer", "@container")):
            yield from font_rules(body)
        elif not selector.startswith("@"):
            yield selector, list(declarations(body))


def preload_fonts(name, critical):
    """Deriva faces latin da cascata e herança do hero, sem mapa por post."""
    nodes = selection(name)
    if name in NEWS_PAGES:
        heroes = [node for node in nodes if node.get("critical_hero")]
    else:
        h1 = next((n for n in nodes if n["tag"] == "h1"), None)
        if h1 is None:
            return []
        heroes = [heading_block(h1, h1)]
    targets = []
    for hero in heroes:
        for node in descendants(hero, include_self=True):
            if (
                node["tag"] == "h1"
                or (name in NEWS_PAGES and node["tag"] == "h2")
                or any(
                    c.endswith(
                        ("-lead", "-lede", "-subtitulo", "-sobrolho", "-sub", "-tese")
                    )
                    for c in node["attrs"].get("class", "").split()
                )
            ):
                targets.extend(descendants(node, include_self=True))
    if name in COMMON_PAGES:
        targets.extend(
            n
            for n in selection(name)
            if n["tag"] in {"a", "button", "summary"}
            and any(
                "sg-cab" in ancestor["attrs"].get("class", "").split()
                for ancestor in ancestors(n)
            )
        )
    entries = list(font_rules(critical))
    computed = {}

    def style(node):
        if node is None:
            return {
                "font-family": "serif",
                "font-weight": "400",
                "font-style": "normal",
            }
        if id(node) in computed:
            return computed[id(node)]
        values = style(node["parent"]).copy()
        if node["tag"] == "em":
            values["font-style"] = "italic"
        matched = []
        for order, (selectors, decls) in enumerate(entries):
            for selector in split_selector(selectors)[::2]:
                if "::" in selector:
                    continue
                try:
                    ok = matches(selector, node)
                except UnsupportedSelector:
                    ok = False
                if ok:
                    rank = (
                        len(re.findall(r"#[\w-]+", selector)),
                        len(re.findall(r"\.[\w-]+|\[[^]]+\]|(?<!:):[\w-]+", selector)),
                        len(re.findall(r"(?:^|[ >+~])([a-zA-Z][\w-]*)", selector)),
                    )
                    matched.append((rank, order, decls))
        ordered = sorted(matched, key=lambda item: item[:2])
        for _, _, decls in ordered:
            for declaration in decls:
                prop, value = declaration.split(":", 1)
                if prop.startswith("--"):
                    values[prop] = value.strip()

        def resolve(value):
            for _ in range(len(values) + 1):
                expanded = re.sub(
                    r"var\((--[\w-]+)\)", lambda m: values.get(m[1], m[0]), value
                )
                if expanded == value:
                    break
                value = expanded
            return value

        for _, _, decls in ordered:
            for declaration in decls:
                prop, value = declaration.split(":", 1)
                value = resolve(value.strip())
                if prop == "font":
                    family = re.search(
                        r"(?:[\d.]+(?:px|rem|em|%|vw|vh)|clamp\([^)]*\))"
                        r"(?:/[^ ]+)?\s+(.+)$",
                        value,
                    )
                    if family:
                        prefix = value[: family.start()]
                        weight = re.search(r"\b([1-9]00)\b", prefix)
                        values.update(
                            {
                                "font-family": family[1],
                                "font-weight": weight[1] if weight else "400",
                                "font-style": "italic"
                                if "italic" in prefix
                                else "normal",
                            }
                        )
                elif prop in {"font-family", "font-weight", "font-style"}:
                    values[prop] = value
        computed[id(node)] = values
        return values

    wanted = set()
    for node in targets:
        values = style(node)
        family = values["font-family"].split(",")[0].strip(" \"'")
        wanted.add((family, values["font-weight"], values["font-style"]))
    faces = {}
    path = ROOT / "static/css/critico" / (name + ".css")
    # A ordem efetiva inclui a deduplicação feita ao gerar o crítico.
    for selector, body in rules(critical):
        if selector != "@font-face":
            continue
        props = dict(d.split(":", 1) for d in declarations(compact(body)))
        if not props.get("unicode-range", "U+0000-00FF").startswith("U+0000-00FF"):
            continue
        for key in sorted(wanted):
            if (
                props["font-family"].strip("\"'") != key[0]
                or props.get("font-style", "normal") != key[2]
                or not font_weight_matches(props.get("font-weight", "400"), key[1])
            ):
                continue
            url = re.search(
                r"url\(\s*['\"]?([^'\")]+)", rewrite_urls(props["src"], path)
            )[1]
            faces[key] = {
                "familia": key[0],
                "peso": key[1],
                "estilo": key[2],
                "arquivo": url.removeprefix("/static/"),
            }
    result = []
    files = set()
    for face in faces.values():
        if face["arquivo"] not in files:
            result.append(face)
            files.add(face["arquivo"])
    if len(result) > 4:
        raise ValueError(f"{name}: mais de quatro fontes no hero")
    return result


def font_weight_matches(descriptor, weight):
    """Aceita peso isolado e intervalo inclusivo de uma face variável."""
    aliases = {"normal": "400", "bold": "700"}
    bounds = [int(aliases.get(value, value)) for value in descriptor.split()]
    return bounds[0] <= int(aliases.get(weight, weight)) <= bounds[-1]


def run(verify=False, output=None):
    directory = output or ROOT / "static/css/critico"
    if not verify:
        directory.mkdir(parents=True, exist_ok=True)
    ok = True
    for name in all_pages():
        css = generate(name)
        path = directory / (name + ".css")
        if REPORTS[name]["gzip"] > LIMIT:
            print(f"{name}: excede {LIMIT} bytes gzip")
            ok = False
        fonts = (
            json.dumps(preload_fonts(name, css), ensure_ascii=False, indent=2) + "\n"
        )
        font_path = directory / (name + ".fontes.json")
        if verify:
            if not font_path.exists() or font_path.read_text() != fonts:
                print(f"Fontes divergentes: {font_path}")
                ok = False
        else:
            font_path.write_text(fonts)
        if verify:
            if not path.exists() or path.read_text() != css:
                print(f"Crítico divergente: {path}")
                ok = False
        else:
            path.write_text(css)
        print(
            f"{name}: {len(css.encode())} bytes bruto; "
            f"{REPORTS[name]['gzip']} bytes gzip nível 9"
        )
    for report in REPORTS.values():
        report["contagem_regras"] = len(report["regras"])
        report["contagem_nao_avaliados"] = len(report["nao_avaliados"])
    print(json.dumps(REPORTS, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--renderizar", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--verificar", action="store_true")
    parser.add_argument(
        "--destino",
        type=Path,
        help="Diretório dos críticos (para verificação isolada).",
    )
    args = parser.parse_args()
    if args.renderizar:
        render_worker(args.renderizar)
    else:
        raise SystemExit(run(args.verificar, args.destino))
