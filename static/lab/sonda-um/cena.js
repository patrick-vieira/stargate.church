// A sonda Hera para mexer: giro com inércia, três pontos, detritos que desviam e o fio dourado.
import * as THREE from "three";
import { partes } from "./modelo.js";
import { materialPerto, LUZP } from "./materia.js";
import { luzes } from "./luz.js";
import { texturaPapel, pedra, sorteio } from "./papel.js";

const PREGA = [.05, -.11, .09];       // os painéis nunca ficam no mesmo plano
const INICIO = { giro: -.62, tomba: .34 };
const TOMBA_MAX = 1.15, TOMBO_PX = .0085, PASSO = .14, FREIO = 3.2;
const ALCANCE = 1.5, EMPURRAO = 1.25, VOLTA = 1.4; // detritos, em metros e 1/s
const QUADRO_LENTO = 22; // ms; acima disso a qualidade cai
// Posições conferidas na maquete; giro e tombo mostram a parte; zoom é o mais perto que a câmera chega.
// O ponto 1 fica fora da beira do prato, para o número e o fio não o cobrirem.
const PONTOS = {
  antena: { p: [-.54, -.5, .98], normal: [0, 0, 1], vista: [-.3, .1], zoom: .46 },
  instrumentos: { p: [0, 1.1, -.2], normal: [0, 1, 0], vista: [-.35, .95], zoom: .44 },
  asas: { p: [3.7, 0, 0], normal: null, vista: [-.42, .22], zoom: .66 },
};
const CONVES = new THREE.Box3(new THREE.Vector3(-.75, .83, -.8), new THREE.Vector3(.75, 1.3, .8)); // os instrumentos, no alto do corpo
const FOLGA = 28, FOLGA_REPOUSO = .94; // px em volta da parte aberta; fração da cena que a sonda ocupa em repouso

// Os oito cantos de uma caixa, levados para o mundo.
function cantos(caixa, matriz, lista) {
  for (let i = 0; i < 8; i++) lista.push(new THREE.Vector3(i & 1 ? caixa.max.x : caixa.min.x, i & 2 ? caixa.max.y : caixa.min.y, i & 4 ? caixa.max.z : caixa.min.z).applyMatrix4(matriz));
  return lista;
}
function contorno(objeto) {
  const lista = [];
  objeto.traverse((m) => { if (!m.isMesh) return; m.geometry.boundingBox || m.geometry.computeBoundingBox(); cantos(m.geometry.boundingBox, m.matrixWorld, lista); });
  return lista;
}
const CAIXA = new THREE.Box3(new THREE.Vector3(-.84, -.86, -.83), new THREE.Vector3(.84, .86, .83));

async function montarSonda(uniformes, tex, segue) {
  const M = partes(materialPerto(uniformes, tex, { grao: 1.15 })), grupo = new THREE.Group(), prato = new THREE.Group();
  const corpo = await M.corpo(segue);
  await segue();
  prato.position.set(0, .02, .86); prato.add(M.antena()); grupo.add(corpo, prato);
  for (const s of [1, -1]) {
    await segue();
    const eixo = new THREE.Group(), g = [0, 1, 2].map((k) => { const x = new THREE.Group(); x.add(M.painel(s, k)); return x; });
    eixo.position.set(s * .83, 0, 0); g[0].position.x = s * .55; g[1].position.x = g[2].position.x = s * 1.56;
    g.forEach((x, k) => x.rotation.set(s * (k ? .087 : .044), PREGA[k] * s, 0));
    eixo.add(M.braco(s), g[0]); g[0].add(g[1]); g[1].add(g[2]); grupo.add(eixo);
    if (s === 1) grupo.userData.asa = eixo;
  }
  grupo.userData.prato = prato;
  return grupo;
}

function criarDetritos(quantos) {
  const s = sorteio(41), forma = { pos: [] };
  pedra({ tri: (a, b, c) => forma.pos.push(...a, ...b, ...c) }, s, [0, 0, 0], 1, [1, 1, 1]);
  const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.Float32BufferAttribute(forma.pos, 3)); geo.computeVertexNormals();
  const malha = new THREE.InstancedMesh(geo, new THREE.MeshLambertMaterial({ flatShading: true }), quantos);
  const cores = ["#b9ab98", "#8f857a", "#d8c9ac", "#6f6a72"].map((c) => new THREE.Color(c)), pedras = [];
  for (let i = 0; i < quantos; i++) {
    let p;
    do p = new THREE.Vector3((s() - .5) * 15, (s() - .5) * 9, (s() - .5) * 8 - .6);
    // Longe do corpo e, do meio para a frente, fora da vista das asas em repouso.
    while ((Math.abs(p.y) < 1.5 && Math.abs(p.z) < 1.8 && Math.abs(p.x) < 6) || (p.z > -2 && Math.abs(p.y) < 4 && Math.abs(p.x) < 6.8));
    const eixo = new THREE.Vector3(s() - .5, s() - .5, s() - .5).normalize();
    pedras.push({ base: p, desvio: new THREE.Vector3(), pos: p.clone(), eixo, giro: s() * 6, fase: s() * 6, r: .025 + s() ** 3 * .13 });
    malha.setColorAt(i, cores[i % cores.length]);
  }
  malha.userData.semSombra = true; malha.userData.cor = malha.material; malha.frustumCulled = false;
  return { malha, pedras };
}

// A montagem vai em passos, com uma pausa entre eles, para não prender a página.
const ENCERRADA = Symbol("cena encerrada");
const pausa = () => globalThis.scheduler?.yield?.() ?? new Promise((r) => setTimeout(r, 0));

export async function iniciar(palco) {
  let encerrar = () => {};
  try { await montar(palco, (f) => { encerrar = f; }); } catch (erro) { encerrar(); if (erro !== ENCERRADA) throw erro; }
}

async function montar(palco, guardarEncerrar) {
  const reduz = matchMedia("(prefers-reduced-motion: reduce)"), tela = palco.querySelector("canvas"), fio = palco.querySelector("[data-fio]");
  const quadroCena = palco.parentElement, cartao = quadroCena.querySelector("[data-cartao]"), corpoCartao = cartao.querySelector("[data-cartao-corpo]"), proximo = cartao.querySelector("[data-proximo]");
  const botoes = [...palco.querySelectorAll("[data-ponto]")], ids = botoes.map((b) => b.dataset.ponto);
  const estreito = () => palco.clientWidth < 600;
  for (const b of botoes) {
    const nome = document.createElement("b"); nome.className = "rotulo"; nome.setAttribute("aria-hidden", "true");
    nome.textContent = document.querySelector(`#ponto-${b.dataset.ponto} h2`).textContent; b.append(nome);
  }

  let quadro = 0, antes = 0, visivel = false, naTela = true, acordar = null, render, cena;
  // Um sinal só para soltar os ouvintes; abortado, a cena acabou.
  const fim = new AbortController(), ouvir = { signal: fim.signal }, observadores = [], texturas = [], alvos = [], compilacoes = [];
  const observar = (o) => { observadores.push(o); o.observe(palco); return o; };
  // Erro na montagem e perda do WebGL passam por aqui: ficam a imagem parada e os textos.
  function encerrar() {
    if (fim.signal.aborted) return;
    fim.abort(); parar(); acordar?.();
    for (const o of observadores) o.disconnect();
    cartao.hidden = true; quadroCena.classList.remove("aberto"); palco.classList.remove("pegando");
    for (const b of botoes) b.setAttribute("aria-expanded", "false");
    for (const b of document.querySelectorAll("[data-ver]")) b.hidden = true;
    palco.dataset.estado = "parada"; delete palco.sonda;
    if (!render) return;
    // compileAsync consulta os programas por temporizador: ele precisa terminar antes de soltar tudo.
    for (const p of render.info.programs) p.isReady = () => true;
    // uma compilação rejeitada também libera
    Promise.allSettled(compilacoes).then(liberar);
  }
  function liberar() {
    cena?.traverse((m) => {
      if (!m.isMesh) return;
      m.geometry.dispose();
      for (const x of new Set([m.material, m.userData.cor, m.userData.prof])) x?.dispose();
      if (m.isInstancedMesh) m.dispose();
    });
    for (const t of texturas) t.dispose();
    // o dispose do alvo leva junto a textura de profundidade
    for (const a of alvos) a.dispose();
    LUZP.kMapa.value = LUZP.cMapa.value = null;
    render.dispose();
    // o que o Three.js guarda por dentro vai junto com o contexto
    if (!render.getContext().isContextLost()) render.forceContextLoss();
  }
  guardarEncerrar(encerrar);
  tela.addEventListener("webglcontextlost", encerrar, ouvir);
  document.addEventListener("visibilitychange", () => { if (document.hidden) parar(); else { acordar?.(); pedir(); } }, ouvir);
  // Com o palco longe da tela ou a aba oculta, a montagem espera.
  const vigia = observar(new IntersectionObserver(([e]) => { naTela = e.isIntersecting; if (naTela) acordar?.(); }, { rootMargin: "300px" }));
  async function segue() {
    await pausa();
    while ((!naTela || document.hidden) && !fim.signal.aborted) await new Promise((r) => { acordar = r; });
    if (fim.signal.aborted) throw ENCERRADA;
  }

  render = new THREE.WebGLRenderer({ canvas: tela, antialias: true, alpha: true, powerPreference: "high-performance" });
  const niveis = [Math.min(devicePixelRatio, 2), 1.5, 1.15, .85].filter((v, i, a) => i === 0 || v < a[0]);
  let nivel = 0;
  await segue();
  cena = new THREE.Scene(); const camera = new THREE.PerspectiveCamera(28, 1, .1, 120);
  cena.add(new THREE.HemisphereLight("#8d9bd0", "#1a1420", 1.4));
  const chave = new THREE.DirectionalLight("#ffe6bd", 2.2); chave.position.set(-5, 7, 6); cena.add(chave);

  const uniformes = { uT: { value: 0 }, uLente: { value: new THREE.Vector3(0, 10, 1000) }, uBrilho: { value: 1 } };
  const tex = await texturaPapel(7, 512, segue);
  texturas.push(tex);
  await segue();
  render.initTexture(tex);
  await segue();
  const nave = await montarSonda(uniformes, tex, segue), incline = new THREE.Group();
  await segue();
  incline.add(nave); cena.add(incline);
  const detritos = criarDetritos(innerWidth < 900 ? 100 : 180); cena.add(detritos.malha);
  await segue();
  const luz = luzes(cena, { de: [-.5, .72, .6], ceu: [.7, .15, .6], tamanho: 0, mapa: innerWidth < 900 ? 1024 : 2048, LUZ: LUZP, alvos });
  luz.raio = 6.4;
  await segue();

  const est = { ...INICIO, vg: 0, vt: 0, alvo: null, aberto: null };
  const olhar = new THREE.Vector3(0, 0, 20), olharAlvo = new THREE.Vector3(); // onde a câmera está e para onde vai
  const cursor = { ativo: false, ndc: new THREE.Vector2() }, raio = new THREE.Raycaster();
  let dist = 20, reserva = 0, sombraEm = [9, 9], soma = 0, conta = 0, sujo = true, tempo = 0;

  function medidas() {
    const w = palco.clientWidth, h = palco.clientHeight;
    render.setPixelRatio(niveis[nivel]); render.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
    const t = Math.tan(camera.fov * Math.PI / 360);
    dist = Math.max((estreito() ? 4.3 : 6.1) / (t * camera.aspect), 3.3 / t);
    incline.rotation.z = estreito() ? -.62 : -.2;
    // Em repouso a sonda cabe inteira: afasta a câmera até o último canto entrar.
    nave.rotation.set(INICIO.tomba, INICIO.giro, 0, "XYZ"); incline.updateMatrixWorld(true);
    for (const q of contorno(nave)) dist = Math.max(dist, q.z + Math.abs(q.x) / (FOLGA_REPOUSO * t * camera.aspect), q.z + Math.abs(q.y) / (FOLGA_REPOUSO * t));
    medirReserva();
    fio.setAttribute("viewBox", `0 0 ${w} ${h}`);
    pedir();
  }

  // Quanto da cena o cartão ocupa à direita; abaixo da cena, nada.
  function medirReserva() { reserva = !cartao.hidden && getComputedStyle(cartao).position === "absolute" ? cartao.offsetWidth + 16 : 0; }

  medidas();
  await segue();
  // Compila antes de desenhar: os materiais da cena e os de profundidade, que só valem com um alvo ativo.
  const normais = render.compileAsync(cena, camera);
  compilacoes.push(normais);
  await segue();
  const malhas = [], alvo = new THREE.WebGLRenderTarget(1, 1);
  alvos.push(alvo);
  nave.traverse((m) => { if (m.isMesh) malhas.push(m); });
  for (const m of malhas) m.material = m.userData.prof;
  render.setRenderTarget(alvo);
  const fundos = render.compileAsync(nave, camera, cena);
  compilacoes.push(fundos);
  render.setRenderTarget(null);
  for (const m of malhas) m.material = m.userData.cor;
  await Promise.all([normais, fundos]);
  alvo.dispose();
  await segue();
  luz(render, 0, 0); render.setRenderTarget(null); sombraEm = [est.giro, est.tomba];
  await segue();

  const parte = (id) => id === "antena" ? contorno(nave.userData.prato) : id === "asas" ? contorno(nave.userData.asa) : cantos(CONVES, nave.matrixWorld, []);

  // A câmera olha reto para -z: acha a posição que põe a parte aberta, inteira, na área livre da cena.
  function enquadrar(id, saida) {
    const w = palco.clientWidth, h = palco.clientHeight, t = Math.tan(camera.fov * Math.PI / 360), ta = t * camera.aspect;
    const e = (FOLGA / w * 2 - 1) * ta, d = ((w - reserva - FOLGA) / w * 2 - 1) * ta, c = (1 - FOLGA / h * 2) * t, pontos = parte(id);
    const extremos = (eixo, menor, maior) => pontos.reduce(([a, b], q) => [Math.max(a, q[eixo] + maior * q.z), Math.min(b, q[eixo] + menor * q.z)], [-Infinity, Infinity]);
    const [xa, xb] = extremos("x", e, d), [ya, yb] = extremos("y", -c, c);
    const z = Math.max((xa - xb) / (d - e), (ya - yb) / (2 * c), dist * PONTOS[id].zoom);
    // no centro da área livre, sem sair do intervalo em que a parte cabe
    saida.set((xa - d * z + xb - e * z) / 2, (ya - c * z + yb + c * z) / 2, z);
  }

  // ---------- pontos, cartão e fio ----------
  const v = new THREE.Vector3(), n = new THREE.Vector3(), olho = new THREE.Vector3(), rl = new THREE.Ray(), corte = new THREE.Vector3();
  function projetar(id) {
    const P = PONTOS[id];
    v.fromArray(P.p); olho.copy(camera.position); nave.worldToLocal(olho);
    let visto = !P.normal || n.fromArray(P.normal).dot(corte.copy(olho).sub(v).normalize()) > .05;
    if (visto) {
      rl.origin.copy(olho); rl.direction.copy(v).sub(olho).normalize();
      const bate = rl.intersectBox(CAIXA, corte);
      if (bate && bate.distanceTo(olho) < v.distanceTo(olho) - .02) visto = false;
    }
    nave.localToWorld(v).project(camera);
    return { x: (v.x + 1) / 2 * palco.clientWidth, y: (1 - v.y) / 2 * palco.clientHeight, visto };
  }

  // O rótulo da antena não pode cobrir o prato: à esquerda, abaixo ou à direita, o primeiro que couber.
  function rotularAntena(botao, q, w, h) {
    const rotulo = botao.querySelector(".rotulo");
    if (!rotulo) return;
    const lw = rotulo.offsetWidth, lh = rotulo.offsetHeight, ps = parte("antena").map((p) => p.project(camera));
    const xs = ps.map((p) => (p.x + 1) / 2 * w), ys = ps.map((p) => (1 - p.y) / 2 * h);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    // à esquerda, o rótulo recua o quanto faltar para sair de cima do prato
    const recuo = Math.max(0, q.x - 18 - (x0 - 4));
    const lados = [["esq", q.x - 18 - recuo - lw, q.y - lh / 2], ["baixo", q.x - lw / 2, q.y + 18], ["dir", q.x + 18, q.y - lh / 2]];
    const serve = lados.find(([, x, y]) => x >= 8 && x + lw <= w - reserva - 8 && y >= 0 && y + lh <= h && !(x < x1 && x + lw > x0 && y < y1 && y + lh > y0));
    const lado = serve ? serve[0] : "baixo";
    botao.classList.toggle("esq", lado === "esq");
    botao.classList.toggle("baixo", lado === "baixo");
    rotulo.style.marginRight = lado === "esq" && recuo ? `${recuo}px` : "";
  }

  const trechos = [...fio.querySelectorAll("path")];
  function desenhar() {
    const w = palco.clientWidth, h = palco.clientHeight, pts = ids.map(projetar);
    pts.forEach((q, i) => {
      const dentro = q.visto && q.x > 22 && q.x < w - 22 && q.y > 22 && q.y < h - 22;
      botoes[i].style.transform = `translate(${q.x - 22}px, ${q.y - 22}px)`;
      botoes[i].classList.toggle("atras", !dentro);
      // o ponto que acabou de receber o foco saiu de vista no caminho de volta: o foco vai para a lista
      if (!dentro && botoes[i] === devolvido && document.activeElement === devolvido) focarNaLista(ids[i]);
      if (ids[i] !== "antena") botoes[i].classList.toggle("esq", q.x + 40 + botoes[i].lastElementChild.offsetWidth > w - reserva - 8);
      else rotularAntena(botoes[i], q, w, h);
    });
    // O fio entra pela esquerda, passa pelos três pontos em ordem e sai pela direita, contornando a sonda.
    const nos = [{ x: -20, y: h * .2 }, ...pts, { x: w + 20, y: h * .82 }];
    const d = nos.slice(1).map((b, i) => {
      const a = nos[i], mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2, fx = mx - w / 2, fy = my - h / 2, l = Math.hypot(fx, fy) || 1;
      const f = Math.min(h * .2, Math.hypot(b.x - a.x, b.y - a.y) * .34);
      return `M${a.x.toFixed(1)} ${a.y.toFixed(1)}Q${(mx + fx / l * f).toFixed(1)} ${(my + fy / l * f).toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
    });
    const ate = est.aberto ? ids.indexOf(est.aberto) + 1 : 0;
    trechos[0].setAttribute("d", d.join(""));
    trechos[1].setAttribute("d", d.slice(0, ate).join(""));
  }

  let origemFoco = null, devolvido = null;
  // a página só rola quando o controle que recebe o foco está fora da janela
  function focar(controle) {
    controle.focus({ preventScroll: true });
    const r = controle.getBoundingClientRect();
    if (r.top < 0 || r.bottom > innerHeight) controle.scrollIntoView({ block: "nearest", behavior: reduz.matches ? "instant" : "smooth" });
  }
  const focarNaLista = (id) => focar(document.querySelector(`[data-ver="${id}"]`));
  function devolver() {
    if (origemFoco.checkVisibility({ visibilityProperty: true })) { devolvido = origemFoco; focar(origemFoco); }
    else focarNaLista(origemFoco.dataset.ponto ?? origemFoco.dataset.ver);
  }
  function abrir(id, origem) {
    const artigo = document.getElementById(`ponto-${id}`), i = ids.indexOf(id);
    origemFoco = origem;
    corpoCartao.replaceChildren(...[...artigo.querySelectorAll("h2, p")].map((e) => e.cloneNode(true)));
    corpoCartao.querySelector("h2").id = "cartao-titulo";
    const depois = ids[(i + 1) % ids.length];
    proximo.dataset.proximo = depois;
    proximo.querySelector("span").textContent = document.querySelector(`#ponto-${depois} h2`).textContent;
    cartao.hidden = false;
    botoes.forEach((b) => b.setAttribute("aria-expanded", String(b.dataset.ponto === id)));
    quadroCena.classList.add("aberto");
    medirReserva();
    if (!reserva) quadroCena.scrollIntoView({ block: "nearest", behavior: reduz.matches ? "auto" : "smooth" });
    est.aberto = id; est.vg = est.vt = 0;
    const [g, t] = PONTOS[id].vista;
    est.alvo = { giro: g + Math.round((est.giro - g) / (2 * Math.PI)) * 2 * Math.PI, tomba: t };
    cartao.querySelector("[data-fechar]").focus({ preventScroll: true });
    pedir();
  }
  function fechar(devolveFoco) {
    if (!est.aberto) return;
    const botao = botoes[ids.indexOf(est.aberto)];
    cartao.hidden = true; botao.setAttribute("aria-expanded", "false");
    quadroCena.classList.remove("aberto"); reserva = 0;
    est.aberto = null; est.vg = est.vt = 0;
    // volta ao repouso pelo caminho mais curto, e os três pontos reaparecem
    est.alvo = { giro: INICIO.giro + Math.round((est.giro - INICIO.giro) / (2 * Math.PI)) * 2 * Math.PI, tomba: INICIO.tomba };
    if (devolveFoco) devolver();
    pedir();
  }
  // o clique de um ponteiro que arrastou não abre; o de Enter e Espaço (detail 0) abre sempre
  botoes.forEach((b) => b.addEventListener("click", (e) => { if (!(arrastou && e.detail > 0)) abrir(b.dataset.ponto, b); }, ouvir));
  for (const b of document.querySelectorAll("[data-ver]")) {
    b.hidden = false;
    b.addEventListener("click", () => { palco.scrollIntoView({ block: "center", behavior: reduz.matches ? "auto" : "smooth" }); abrir(b.dataset.ver, b); }, ouvir);
  }
  cartao.querySelector("[data-fechar]").addEventListener("click", () => fechar(true), ouvir);
  proximo.addEventListener("click", () => abrir(proximo.dataset.proximo, origemFoco), ouvir);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") fechar(true); }, ouvir);
  document.addEventListener("click", (e) => { if (!cartao.contains(e.target) && !e.target.closest("[data-ponto], [data-ver]") && !arrastou) fechar(false); }, ouvir);

  // ---------- mouse, dedo e teclado ----------
  let arrasto = null, arrastou = false;
  // um arrasto anterior não pode impedir o toque fora da cena de fechar o cartão
  document.addEventListener("pointerdown", () => { if (!arrasto) arrastou = false; }, { capture: true, ...ouvir });
  const apontar = (e) => {
    const r = tela.getBoundingClientRect();
    cursor.ndc.set((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2);
    cursor.ativo = true; pedir();
  };
  // um só ponteiro conduz o gesto; enquanto ele durar, os outros são ignorados
  const alheio = (e) => !!arrasto && arrasto.id !== e.pointerId;
  palco.addEventListener("pointerdown", (e) => {
    if (arrasto || e.target.closest("[data-cartao]") || e.button > 0) return;
    arrastou = false;
    arrasto = { id: e.pointerId, x: e.clientX, y: e.clientY, t: e.timeStamp };
    // começando num ponto, a sonda só é tocada se o gesto passar do limiar
    if (!e.target.closest("button")) { est.vg = est.vt = 0; est.alvo = null; }
    apontar(e);
  }, ouvir);
  palco.addEventListener("pointermove", (e) => {
    if (alheio(e)) return;
    apontar(e);
    if (!arrasto) return;
    const dx = e.clientX - arrasto.x, dy = e.pointerType === "touch" ? 0 : e.clientY - arrasto.y;
    if (!arrastou && Math.hypot(dx, dy) < 4) return;
    if (!arrastou) { arrastou = true; est.alvo = null; palco.setPointerCapture(e.pointerId); palco.classList.add("pegando"); }
    const dt = Math.max(8, e.timeStamp - arrasto.t) / 1000;
    const porPx = Math.PI / palco.clientWidth; // a largura toda da cena dá meia-volta
    est.giro += dx * porPx;
    est.tomba = THREE.MathUtils.clamp(est.tomba + dy * TOMBO_PX, -TOMBA_MAX, TOMBA_MAX);
    est.vg = THREE.MathUtils.clamp(dx * porPx / dt, -6, 6); est.vt = THREE.MathUtils.clamp(dy * TOMBO_PX / dt, -4, 4);
    Object.assign(arrasto, { x: e.clientX, y: e.clientY, t: e.timeStamp });
  }, ouvir);
  const soltar = (e, inercia) => {
    if (!arrasto || alheio(e)) return;
    if (!inercia || e.timeStamp - arrasto.t > 80 || reduz.matches) est.vg = est.vt = 0;
    arrasto = null; palco.classList.remove("pegando");
    if (e.pointerType === "touch") cursor.ativo = false;
    pedir();
  };
  // na janela: soltar fora do palco, antes de haver captura, também encerra
  addEventListener("pointerup", (e) => soltar(e, true), ouvir);
  addEventListener("pointercancel", (e) => soltar(e, false), ouvir);
  // a captura implícita do toque num ponto é trocada pela do palco: só a perda da do palco encerra
  palco.addEventListener("lostpointercapture", (e) => { if (e.target === palco) soltar(e, false); }, ouvir);
  palco.addEventListener("pointerleave", (e) => { if (alheio(e)) return; cursor.ativo = false; pedir(); }, ouvir);
  palco.addEventListener("keydown", (e) => {
    const seta = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!seta || e.target.closest("[data-cartao]")) return;
    e.preventDefault(); est.alvo = null;
    if (reduz.matches) { est.giro += seta[0] * PASSO; est.tomba += seta[1] * PASSO; }
    else { est.vg += seta[0] * PASSO * FREIO; est.vt += seta[1] * PASSO * FREIO; }
    est.tomba = THREE.MathUtils.clamp(est.tomba, -TOMBA_MAX, TOMBA_MAX);
    pedir();
  }, ouvir);

  // ---------- quadro a quadro ----------
  const molde = new THREE.Object3D(), perto = new THREE.Vector3(), alvoDesvio = new THREE.Vector3();
  function moverDetritos(dt, calmo) {
    if (cursor.ativo) raio.setFromCamera(cursor.ndc, camera);
    let mexendo = false;
    detritos.pedras.forEach((p, i) => {
      alvoDesvio.set(0, 0, 0);
      if (cursor.ativo) {
        raio.ray.closestPointToPoint(p.base, perto);
        const d = perto.distanceTo(p.base);
        if (d < ALCANCE) alvoDesvio.copy(p.base).sub(perto).normalize().multiplyScalar((1 - d / ALCANCE) * EMPURRAO);
      }
      const foge = alvoDesvio.lengthSq() > p.desvio.lengthSq();
      if (calmo) p.desvio.copy(alvoDesvio);
      else p.desvio.lerp(alvoDesvio, 1 - Math.exp(-dt * (foge ? 9 : VOLTA)));
      if (p.desvio.distanceToSquared(alvoDesvio) > 1e-5) mexendo = true;
      p.pos.copy(p.base).add(p.desvio);
      if (!calmo) p.pos.y += Math.sin(tempo * .35 + p.fase) * .07;
      molde.position.copy(p.pos); molde.quaternion.setFromAxisAngle(p.eixo, p.giro + (calmo ? 0 : tempo * .18) + p.desvio.length() * 2); molde.scale.setScalar(p.r);
      molde.updateMatrix(); detritos.malha.setMatrixAt(i, molde.matrix);
    });
    detritos.malha.instanceMatrix.needsUpdate = true;
    return mexendo;
  }

  function passo(agora) {
    quadro = 0;
    const ms = antes ? agora - antes : 16, dt = Math.min(ms, 50) / 1000, calmo = reduz.matches;
    antes = agora; tempo += dt;
    const k = calmo ? 1 : 1 - Math.exp(-dt * 5);
    if (est.alvo) { est.giro += (est.alvo.giro - est.giro) * k; est.tomba += (est.alvo.tomba - est.tomba) * k; }
    else if (!arrasto && !calmo) {
      est.giro += est.vg * dt; est.tomba = THREE.MathUtils.clamp(est.tomba + est.vt * dt, -TOMBA_MAX, TOMBA_MAX);
      const f = Math.exp(-dt * FREIO); est.vg *= f; est.vt *= f;
      if (Math.abs(est.vg) < .01) est.vg = 0;
      if (Math.abs(est.vt) < .01) est.vt = 0;
    }
    nave.rotation.set(est.tomba, est.giro, 0, "XYZ");
    incline.updateMatrixWorld(true);
    const P = est.aberto && PONTOS[est.aberto];
    if (P) enquadrar(est.aberto, olharAlvo); else olharAlvo.set(0, 0, dist);
    olhar.lerp(olharAlvo, k);
    camera.position.copy(olhar);
    camera.lookAt(olhar.x, olhar.y, 0);
    camera.updateMatrixWorld();

    const andando = moverDetritos(dt, calmo);
    if (Math.abs(est.giro - sombraEm[0]) + Math.abs(est.tomba - sombraEm[1]) > (nivel ? .03 : .006)) {
      sombraEm = [est.giro, est.tomba];
      luz(render, 0, 0); render.setRenderTarget(null);
    }
    render.render(cena, camera);
    desenhar();
    palco.dataset.estado = "viva";

    if (ms < 250) { soma += ms; conta++; }
    if (conta === 90) {
      if (soma / conta > QUADRO_LENTO && nivel < niveis.length - 1) { nivel++; medidas(); }
      soma = conta = 0;
    }
    const assentando = andando || arrasto || est.vg || est.vt || olhar.distanceTo(olharAlvo) > .01 || (est.alvo && Math.abs(est.alvo.giro - est.giro) + Math.abs(est.alvo.tomba - est.tomba) > .002);
    if (!calmo || assentando || sujo) { sujo = false; pedir(); } else antes = 0;
  }
  function pedir() { if (visivel && !document.hidden && !quadro && !fim.signal.aborted) quadro = requestAnimationFrame(passo); }
  function parar() { cancelAnimationFrame(quadro); quadro = 0; antes = 0; }

  reduz.addEventListener("change", () => { est.vg = est.vt = 0; sujo = true; pedir(); }, ouvir);
  observar(new ResizeObserver(() => { sujo = true; medidas(); }));
  vigia.disconnect();
  // O primeiro quadro sai como os outros: só com o palco na tela e a aba visível.
  observar(new IntersectionObserver(([e]) => { visivel = e.isIntersecting; if (visivel) pedir(); else parar(); }));

  // Só para o roteiro de prova (provar.mjs): lê o estado, sem mudar nada.
  palco.sonda = {
    angulo: () => ({ giro: est.giro, tomba: est.tomba }),
    quadrosPedidos: () => quadro,
    nivel: () => niveis[nivel],
    placa: () => { const gl = render.getContext(), e = gl.getExtension("WEBGL_debug_renderer_info"); return gl.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : gl.RENDERER); },
    triangulos: () => render.info.render.triangles,
    // caixa, em px da janela, da sonda inteira (sem id) ou da parte que o ponto explica
    caixa: (id) => {
      const r = tela.getBoundingClientRect(), qs = (id ? parte(id) : contorno(nave)).map((q) => q.project(camera));
      const xs = qs.map((q) => r.x + (q.x + 1) / 2 * r.width), ys = qs.map((q) => r.y + (1 - q.y) / 2 * r.height);
      return { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) };
    },
    // distância média, ao raio do cursor em (x, y), das pedras cujo lugar de descanso está perto dele
    distancia: (x, y) => {
      const r = tela.getBoundingClientRect(), mira = new THREE.Raycaster();
      mira.setFromCamera(new THREE.Vector2((x - r.left) / r.width * 2 - 1, 1 - (y - r.top) / r.height * 2), camera);
      const d = detritos.pedras.filter((p) => mira.ray.distanceToPoint(p.base) < ALCANCE).map((p) => mira.ray.distanceToPoint(p.pos));
      return { n: d.length, media: d.reduce((a, b) => a + b, 0) / (d.length || 1) };
    },
    // recorte central da cena (frações da largura e da altura), sem fundo: é o que o CSS põe no lugar da imagem parada
    foto: (qualidade, fx, fy) => {
      render.render(cena, camera);
      const sw = Math.round(tela.width * fx), sh = Math.round(tela.height * fy);
      const c = document.createElement("canvas"); c.width = Math.min(1100, sw); c.height = Math.round(c.width * sh / sw);
      c.getContext("2d").drawImage(tela, (tela.width - sw) / 2, (tela.height - sh) / 2, sw, sh, 0, 0, c.width, c.height);
      return c.toDataURL("image/webp", qualidade);
    },
  };
}
