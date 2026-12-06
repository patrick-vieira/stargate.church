"""Fumo pós-deploy.

No Runner, após o deploy: python scripts/fumo_deploy.py <url-base> <sha40>
Retorna 0 se todas as verificações passarem, 1 para falhas e 2 para uso inválido.
"""

import argparse
import json
import re
import sys
import time
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class RedirectMesmoHost(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(req.full_url).hostname != urlsplit(newurl).hostname:
            raise URLError("redirect para outro host bloqueado")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


urlopen = build_opener(RedirectMesmoHost()).open


def verificar_versao(corpo, sha):
    try:
        dados = json.loads(corpo)
    except (ValueError, UnicodeDecodeError):
        return False, "JSON inválido"
    recebido = dados.get("build_sha") if isinstance(dados, dict) else None
    if recebido != sha:
        return False, f"build_sha divergente: esperado {sha}, recebido {recebido!r}"
    return True, f"build_sha {sha}"


class EstaticosParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rotas = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        rota = None
        if tag == "script":
            rota = attrs.get("src")
        elif tag == "link" and "stylesheet" in attrs.get("rel", "").lower().split():
            rota = attrs.get("href")
        if rota and rota.startswith("/static/") and rota not in self.rotas:
            self.rotas.append(rota)


def extrair_estaticos(html):
    parser = EstaticosParser()
    parser.feed(html)
    return parser.rotas


def obter(url, timeout):
    pedido = Request(url, headers={"User-Agent": "stargate-fumo/1.0"})
    try:
        with urlopen(pedido, timeout=timeout) as resposta:
            corpo = resposta.read()
            return resposta.status == 200, corpo, f"HTTP {resposta.status}"
    except (OSError, URLError, HTTPError, ValueError) as erro:
        return False, b"", str(erro)


def positivo(valor):
    numero = float(valor)
    if not 0 < numero < float("inf"):
        raise argparse.ArgumentTypeError("deve ser positivo e finito")
    return numero


def tentativas_validas(valor):
    numero = int(valor)
    if numero < 1:
        raise argparse.ArgumentTypeError("deve ser pelo menos 1")
    return numero


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("sha")
    parser.add_argument("--timeout", type=positivo, default=10)
    parser.add_argument("--tentativas", type=tentativas_validas, default=3)
    try:
        args = parser.parse_args(argv)
        if not re.fullmatch(r"[0-9a-fA-F]{40}", args.sha):
            parser.error("sha deve conter exatamente 40 caracteres hexadecimais")
        base = urlsplit(args.url)
        if (
            base.scheme not in {"http", "https"}
            or not base.hostname
            or base.username
            or base.password
            or base.query
            or base.fragment
            or base.path not in {"", "/"}
        ):
            parser.error("url deve ser uma base HTTP(S), sem caminho ou credenciais")
    except SystemExit as erro:
        return erro.code

    resultados = []

    def registrar(rota, ok, detalhe):
        resultados.append(ok)
        print(f"{'OK' if ok else 'FALHA'} {rota} {detalhe}")

    def buscar(rota):
        return obter(urljoin(args.url.rstrip("/") + "/", rota), args.timeout)

    for tentativa in range(args.tentativas):
        ok, _, detalhe = buscar("/saude/")
        if ok or tentativa == args.tentativas - 1:
            break
        time.sleep(2)
    registrar("/saude/", ok, detalhe)
    ok, corpo, detalhe = buscar("/versao/")
    if ok:
        ok, detalhe = verificar_versao(corpo, args.sha)
    registrar("/versao/", ok, detalhe)
    html = ""
    for rota in ("/", "/noticias/", "/series/ia-na-ficcao/", "/sitemap.xml"):
        ok, corpo, detalhe = buscar(rota)
        registrar(rota, ok, detalhe)
        if rota == "/" and ok:
            html = corpo.decode("utf-8", errors="replace")
    estaticos = extrair_estaticos(html)
    if not estaticos:
        registrar("/static/", False, "nenhum CSS ou script local encontrado no HTML")
    for rota in estaticos:
        ok, _, detalhe = buscar(rota)
        registrar(rota, ok, detalhe)
    print(f"fumo: {sum(resultados)}/{len(resultados)} OK")
    return 0 if all(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
