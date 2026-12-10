"""Gateway de laboratório. Sem CLI de produção nem leitura de credenciais.

O adaptador HTTP recebe transporte por injecção. Nenhum retry upstream.
Estado SQLite dedicado, permanente, serializado entre processos.
"""

import copy
from contextlib import closing
import datetime
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer


class Denied(Exception):
    pass


class Gateway:
    def __init__(self, state, provider, model, transport, now=None):
        if provider not in {"groq", "openrouter"}:
            raise ValueError("provedor inválido")
        if not model or (provider == "openrouter" and not model.endswith(":free")):
            raise ValueError("modelo inválido")
        self.provider, self.model, self.transport = provider, model, transport
        self.now = now or (
            lambda: datetime.datetime.now(datetime.timezone.utc).timestamp()
        )
        self.state = str(state)
        with closing(self.connect()) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS control (id INTEGER PRIMARY KEY CHECK(id=1), stop TEXT, inflight INTEGER, clock REAL)"
            )
            db.execute("INSERT OR IGNORE INTO control VALUES (1, '', 0, 0)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS requests (at REAL, provider TEXT, reserved INTEGER)"
            )

    def connect(self):
        db = sqlite3.connect(self.state, timeout=10, isolation_level=None)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def stopped(self):
        with closing(self.connect()) as db:
            stop, inflight = db.execute("SELECT stop,inflight FROM control").fetchone()
            return bool(stop or inflight)

    def prepare(self, body):
        allowed = {
            "model",
            "messages",
            "max_tokens",
            "max_completion_tokens",
            "temperature",
            "top_p",
            "tools",
            "tool_choice",
            "stream",
            "stream_options",
            "provider",
            "n",
        }
        if not isinstance(body, dict) or set(body) - allowed:
            raise Denied("campos não autorizados")
        if body.get("model") != self.model or body.get("n", 1) != 1:
            raise Denied("modelo ou multiplicidade não autorizados")
        if not isinstance(body.get("messages"), list) or not body["messages"]:
            raise Denied("mensagens obrigatórias")
        # Só texto e tool calls; URLs/imagens/áudio não cabem no orçamento por bytes.
        for message in body["messages"]:
            if not isinstance(message, dict) or set(message) - {
                "role",
                "content",
                "tool_calls",
                "tool_call_id",
                "name",
            }:
                raise Denied("mensagem inválida")
            if message.get("role") not in {"system", "user", "assistant", "tool"}:
                raise Denied("papel inválido")
            if message.get("content") is not None and not isinstance(
                message["content"], str
            ):
                raise Denied("só texto")
        payload = copy.deepcopy(body)
        if "max_tokens" in payload and "max_completion_tokens" in payload:
            raise Denied("limites ambíguos")
        output = payload.pop("max_completion_tokens", payload.get("max_tokens", 512))
        if type(output) is not int or not 1 <= output <= 2048:
            raise Denied("limite de saída inválido")
        payload["max_tokens"] = output
        payload["n"] = 1
        payload.pop("provider", None)
        if self.provider == "openrouter":
            payload["provider"] = {
                "data_collection": "deny",
                "allow_fallbacks": False,
                "require_parameters": True,
                "max_price": {"prompt": 0, "completion": 0, "request": 0, "image": 0},
            }
        # Reserva de unidades conservadoras: bytes UTF-8 + margem + saída máxima.
        # Não é tokenização validada do chat template remoto: validar antes de uso vivo.
        reserve = len(json.dumps(payload, ensure_ascii=False).encode()) + 4096 + output
        if reserve > 100000:
            raise Denied("pedido excede orçamento")
        return payload, reserve

    def call(self, body):
        payload, reserve = self.prepare(body)
        db = self.connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            stop, inflight, previous = db.execute(
                "SELECT stop,inflight,clock FROM control"
            ).fetchone()
            now = self.now()
            if stop or inflight or now < previous:
                raise Denied("gateway bloqueado: revisão humana necessária")
            if self.provider == "groq":
                count, tokens = db.execute(
                    "SELECT count(*),coalesce(sum(reserved),0) FROM requests WHERE provider='groq' AND at>=?",
                    (now - 86400,),
                ).fetchone()
                if count >= 20 or tokens + reserve > 100000:
                    raise Denied("quota local esgotada")
            db.execute(
                "INSERT INTO requests VALUES (?,?,?)", (now, self.provider, reserve)
            )
            db.execute("UPDATE control SET inflight=1,clock=?", (now,))
            db.commit()  # gravado ANTES de sair para o transporte
        except BaseException:
            db.rollback()
            db.close()
            raise
        db.close()
        try:
            status, response = self.transport(self.provider, payload)
        except Exception:
            self.finish("transport_error")
            raise Denied("transporte interrompido; revisão humana necessária") from None
        # Toda falha é terminal; corpo de erro upstream não é reflectido/logado.
        if status == 429:
            self.finish("upstream_rate_limit")
            raise Denied("limite atingido; revisão humana necessária")
        if not 200 <= status < 300:
            self.finish("upstream_error")
            raise Denied("upstream recusou; revisão humana necessária")
        self.finish("")
        return status, response

    def finish(self, reason):
        with closing(self.connect()) as db:
            db.execute("UPDATE control SET inflight=0,stop=?", (reason,))


def server(gateway, port=0):
    """Loopback, transporte injectado; resposta terminal 400 evita o retry por 429.

    O upstream é não streaming; SSE é sintetizado após a resposta. Deve ser
    aferida com o OpenCode fixado antes de inferência.
    """

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # nenhum corpo, header, credencial ou erro upstream nos logs

        def do_POST(self):
            try:
                if self.path != "/v1/chat/completions":
                    raise Denied("rota não autorizada")
                size = int(self.headers.get("Content-Length", "0"))
                if self.headers.get("Transfer-Encoding") or not 0 < size <= 100000:
                    raise Denied("tamanho inválido")
                body = json.loads(self.rfile.read(size))
                streaming = body.get("stream") is True
                body["stream"] = False
                body.pop("stream_options", None)
                status, response = gateway.call(body)
            except (Denied, ValueError, TypeError, AttributeError):
                status, response = (
                    400,
                    {
                        "error": {
                            "type": "lab_stop",
                            "message": "Lab encerrado; revisão humana necessária.",
                        }
                    },
                )
            content_type = "application/json"
            if status == 200 and streaming:
                chunks = []
                for choice in response.get("choices", []):
                    delta = copy.deepcopy(choice.get("message", {}))
                    for index, tool in enumerate(delta.get("tool_calls", [])):
                        tool["index"] = index
                    chunk = {
                        key: response[key]
                        for key in ("id", "model", "created")
                        if key in response
                    }
                    chunk["object"] = "chat.completion.chunk"
                    chunk["choices"] = [
                        {
                            "index": choice.get("index", 0),
                            "delta": delta,
                            "finish_reason": None,
                        }
                    ]
                    chunks.append("data: " + json.dumps(chunk) + "\n\n")
                    chunk["choices"] = [
                        {
                            "index": choice.get("index", 0),
                            "delta": {},
                            "finish_reason": choice.get("finish_reason", "stop"),
                        }
                    ]
                    chunks.append("data: " + json.dumps(chunk) + "\n\n")
                chunks.append("data: [DONE]\n\n")
                raw = "".join(chunks).encode()
                content_type = "text/event-stream"
            else:
                raw = json.dumps(response).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    return HTTPServer(("127.0.0.1", port), Handler)


def fixed_transport(credential_loader):
    """Transporte vivo, não invocado nos testes: destinos fixos e sem redirects.

    O chamador deve primeiro validar isolamento, conta free, catálogo do dia e
    tokenizador. A chave nunca é lida por este módulo: loader isolado injectado.
    """
    import urllib.error
    import urllib.request

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    endpoints = {
        "groq": "https://api.groq.com/openai/v1/chat/completions",
        "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    }

    def send(provider, payload):
        request = urllib.request.Request(
            endpoints[provider],
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": "Bearer " + credential_loader(provider),
                "Content-Type": "application/json",
                "User-Agent": "easyon-lab/pesq-42",
            },
        )
        try:
            with opener.open(request, timeout=90) as response:
                raw = response.read(4 * 1024 * 1024 + 1)
                if len(raw) > 4 * 1024 * 1024:
                    raise ValueError("resposta excessiva")
                return response.status, json.loads(raw)
        except urllib.error.HTTPError as error:
            status = error.code
            error.close()
            return status, {}  # nunca reflectir erro ou headers remotos

    return send


def supervise(gateway, command, cwd, env):
    """Encerra só o filho criado aqui quando o latch dispara; sem shell.

    cwd/env devem apontar para sandbox já aferido. Não implementa o isolamento.
    """
    import subprocess
    import time

    with subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as child:
        while child.poll() is None:
            with closing(gateway.connect()) as db:
                latched = bool(db.execute("SELECT stop FROM control").fetchone()[0])
            if latched:
                child.terminate()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
                return 78
            time.sleep(0.02)
        return child.returncode
