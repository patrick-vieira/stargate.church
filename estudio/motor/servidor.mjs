import http from "node:http"; import { readFile, open } from "node:fs/promises"; import { join, normalize, extname } from "node:path";
const TIPO = { ".html": "text/html; charset=utf-8", ".mjs": "text/javascript", ".js": "text/javascript", ".png": "image/png", ".json": "application/json" };
// Servidor só desta pasta e das montadas ({ "/endereço/": pasta }). Aceita POST /quadro, que entrega os pontos crus do quadro a quem grava.
export async function servir(raiz, aoQuadro, montadas = {}) {
  const s = http.createServer(async (q, r) => {
    if (q.method === "POST") { const p = []; for await (const c of q) p.push(c); await aoQuadro?.(Buffer.concat(p), q.url); r.end("ok"); return; }
    const u = decodeURIComponent(q.url.split("?")[0]), [de, para] = Object.entries(montadas).find(([k]) => u.startsWith(k)) ?? ["/", raiz];
    const c = normalize(join(para, u.slice(de.length))); if (c !== para && !c.startsWith(para + "/")) { r.writeHead(403).end(); return; }
    try { const h = { "content-type": TIPO[extname(c)] ?? (c.endsWith("/") ? TIPO[".html"] : "application/octet-stream"), "cache-control": "no-store" }, m = /^bytes=(\d+)-(\d+)$/.exec(q.headers.range ?? "");
      if (m) { const f = await open(c); try { const n = +m[2]-m[1]+1, b = Buffer.allocUnsafe(n), { bytesRead } = await f.read(b,0,n,+m[1]); r.writeHead(206, { ...h, "content-length": bytesRead }).end(b.subarray(0,bytesRead)); } finally { await f.close(); } return; }
      const d = await readFile(c.endsWith("/") ? c + "index.html" : c); r.writeHead(200, h).end(d); } catch { r.writeHead(404).end(); } });
  await new Promise(f => s.listen(0, "127.0.0.1", f)); return { porta: s.address().port, fechar: () => s.close() };
}
