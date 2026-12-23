// Abre exemplo/index.html, desenha um quadro e diz se houve erro: node exemplo/provar.mjs
import { abrir } from "../motor/navegador.mjs"; import { servirHera } from "../mundos/hera/servir.mjs";
const s = await servirHera(), n = await abrir(); let e = 0;
try { const p = await n.newPage(); p.on("pageerror", x => { e++; console.log("ERRO",x.message); }); await p.goto(`http://127.0.0.1:${s.porta}/exemplo/index.html?parado&l=640&n=8`); await p.waitForFunction("window.pronto",{ timeout: 40000 }); console.log("exemplo:", await p.evaluate(() => { desenhar(3); const b = pixels(); let m = 0; for (let i = 0; i < b.length; i += 4) m += b[i]; return "brilho médio "+(m/(b.length/4)).toFixed(1); }), "erros:", e); } finally { await n.close(); s.fechar(); }
