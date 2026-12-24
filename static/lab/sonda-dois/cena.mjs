import * as THREE from "three";
import { criarNave } from "./nave.mjs";
import { criarDetritos } from "./detritos.mjs";

const INICIAL = { x: .43, y: -.32 };
const VISTAS = {
  antena: { x: .23, y: -.16, z: .10 },
  instrumentos: { x: .98, y: -.05, z: .10 },
  asas: { x: .25, y: -.40, z: .04 },
};
const INCLINACAO = .10;
const MARGEM = 22;
const ESPACO_ROTULOS = 77;
const VOLTA = Math.PI * 2;
const IMPULSO_ARRASTO = 4.9;
const RAIO_TOQUE = 22;
const MARGEM_FIO = 14;

export function iniciar(palco) {
  // Teste do contexto antes de carregar a geometria; o pôster permanece visível.
  const canvas = document.createElement("canvas");
  const opcoes = { alpha: true, antialias: true };
  const contexto = canvas.getContext("webgl2", opcoes) ?? canvas.getContext("webgl", opcoes);
  if (!contexto) return;
  const renderer = new THREE.WebGLRenderer({ canvas, context: contexto, ...opcoes });
  const cena = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-6, 6, 3, -3, .1, 45);
  camera.position.z = 20;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;

  const principal = new THREE.DirectionalLight("#ffe4bb", 2.6);
  principal.position.set(-3.2, 5, 5);
  const recorte = new THREE.DirectionalLight("#d2deff", 1.55);
  recorte.position.set(3, 2, -5);
  const preenchimento = new THREE.DirectionalLight("#e3ebff", 1.2);
  preenchimento.position.set(1, -2, 5);
  cena.add(principal, recorte, preenchimento, new THREE.HemisphereLight("#d5e1f5", "#463450", 1.3));
  const { grupo, pontos, enquadramentos } = criarNave();
  cena.add(grupo);
  const detritos = criarDetritos(cena);

  const interacao = palco.querySelector(".interacao");
  const visor = palco.querySelector(".visor");
  const fio = palco.querySelector(".fio path");
  const destaque = fio.cloneNode(false);
  destaque.classList.add("destaque");
  fio.after(destaque);
  const botoes = [...palco.querySelectorAll("[data-ponto]")];
  const cartao = palco.parentElement.querySelector("#cartao");
  const fecharBotao = cartao.querySelector(".fechar");
  const conteudo = cartao.querySelector(".conteudo-cartao");
  const gestos = document.querySelector("#gestos");
  const reserva = palco.querySelector(".reserva");
  const consulta = matchMedia("(prefers-reduced-motion: reduce)");
  const ray = new THREE.Raycaster();
  const frente = new THREE.Vector3(0, 0, 1);
  const posicao = new THREE.Vector3();
  const normal = new THREE.Vector3();
  const canto = new THREE.Vector3();
  const areaPeca = new THREE.Box2();
  const caixaCorpo = new THREE.Box2();
  const quadroCamera = { escala: 0, x: 0, y: 0 };
  let faixaCartao = null;

  const barreira = new THREE.Mesh(new THREE.BoxGeometry(1.66, 1.76, 1.66));
  grupo.add(barreira);
  barreira.visible = false;
  barreira.geometry.computeBoundingBox();
  const corpo = [{ malha: barreira, caixa: barreira.geometry.boundingBox }];
  const asas = grupo.children.flatMap(raiz => {
    const pecas = enquadramentos.asas.filter(({ malha }) => raiz.getObjectById(malha.id));
    if (!pecas.length) return [];
    const painelCentral = pecas[2];
    return [{
      pecas, peca: painelCentral.malha, posicao: painelCentral.caixa.getCenter(new THREE.Vector3()),
      lado: Math.sign(raiz.position.x),
    }];
  });
  // Use a borda de baixo do prato e o convés junto às câmeras.
  pontos.antena.posicao.set(0, -.50, .23);
  pontos.instrumentos.posicao.set(.04, 1.19, -.40);
  let asaVisivel;
  let asaAberta;

  let largura, altura, cursor, gesto, alvo, aberto;
  let quadro = 0, anterior = 0, quadros = 0;
  let dentro = false, perdido = false, pronto = false;
  let dpr = Math.min(devicePixelRatio, 2);
  let janela = 0, amostras = 0;
  const angulo = { ...INICIAL, z: INCLINACAO };
  const velocidade = { x: 0, y: 0 };

  function dimensionar() {
    largura = palco.clientWidth;
    altura = palco.clientHeight;
    if (!largura || !altura) return;
    renderer.setPixelRatio(dpr);
    renderer.setSize(largura, altura, false);
    solicitar();
  }

  // A câmera ortográfica projeta os limites de cada peça sem perder as dobras das asas.
  function medir(pecas) {
    areaPeca.makeEmpty();
    for (const { malha, caixa } of pecas) {
      for (const x of [caixa.min.x, caixa.max.x]) {
        for (const y of [caixa.min.y, caixa.max.y]) {
          for (const z of [caixa.min.z, caixa.max.z]) {
            canto.set(x, y, z).applyMatrix4(malha.matrixWorld);
            areaPeca.expandByPoint(canto);
          }
        }
      }
    }
    return areaPeca;
  }

  function enquadrar(id) {
    return id === "asas" ? asaAberta.pecas : enquadramentos[id];
  }

  function atualizarCamera(fator) {
    let escala = Math.max(12.9 / largura, 2.8 / (altura - ESPACO_ROTULOS - MARGEM));
    let x = 0;
    let y = .08 + 20 * escala;
    if (aberto) {
      const { min, max } = medir(enquadrar(aberto.dataset.ponto));
      const topo = ESPACO_ROTULOS;
      const direita = largura - MARGEM;
      const calcularEscala = (esquerda, base) => {
        if (base <= topo || direita <= esquerda) return Infinity;
        return Math.max((max.x - min.x) / (direita - esquerda), (max.y - min.y) / (base - topo));
      };
      let esquerda = MARGEM;
      let base = faixaCartao?.topo ?? altura - MARGEM;
      escala = calcularEscala(esquerda, base);
      if (faixaCartao) {
        const lateral = calcularEscala(faixaCartao.direita, altura - MARGEM);
        if (lateral < escala) {
          esquerda = faixaCartao.direita;
          base = altura - MARGEM;
          escala = lateral;
        }
      }
      x = (min.x + max.x) / 2 - ((esquerda + direita - largura) / 2) * escala;
      y = (min.y + max.y) / 2 + ((base + topo - altura) / 2) * escala;
    }
    x = THREE.MathUtils.lerp(quadroCamera.x, x, fator);
    y = THREE.MathUtils.lerp(quadroCamera.y, y, fator);
    escala = THREE.MathUtils.lerp(quadroCamera.escala || escala, escala, fator);
    const movendo = Math.max(Math.abs(x - quadroCamera.x), Math.abs(y - quadroCamera.y),
      Math.abs(escala - quadroCamera.escala) * largura) > escala * .1;
    Object.assign(quadroCamera, { x, y, escala });
    camera.right = largura * escala / 2;
    camera.left = -camera.right;
    camera.top = altura * escala / 2;
    camera.bottom = -camera.top;
    camera.position.x = x;
    camera.position.y = y;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    return movendo;
  }

  function projetar(x, y) {
    const { x: cx, y: cy, escala } = quadroCamera;
    return { x: largura / 2 + (x - cx) / escala, y: altura / 2 - (y - cy) / escala };
  }

  function localizar(ancora) {
    posicao.copy(ancora.posicao).applyMatrix4(ancora.peca.matrixWorld);
    ray.set(posicao, frente);
    if (ray.intersectObject(barreira, false).length) return null;
    if (ancora.normal && normal.copy(ancora.normal).transformDirection(ancora.peca.matrixWorld).z < .13) return null;
    return { ...projetar(posicao.x, posicao.y), z: posicao.z };
  }

  function atualizarPontos() {
    const { min, max } = caixaCorpo.copy(medir(corpo));
    const topoEsquerdo = projetar(min.x, max.y);
    const baseDireita = projetar(max.x, min.y);
    const esquerda = topoEsquerdo.x - MARGEM_FIO;
    const direita = baseDireita.x + MARGEM_FIO;
    const topo = topoEsquerdo.y - MARGEM_FIO;
    const base = baseDireita.y + MARGEM_FIO;
    const cantos = [[esquerda, topo], [direita, topo], [direita, base], [esquerda, base]];
    const disponiveis = [topo >= RAIO_TOQUE, direita <= largura - 60, base <= altura - 48, esquerda >= 60];
    const cartaoEmClose = aberto && (esquerda < 0 || direita > largura || topo < 0 || base > altura);
    const candidatas = (asaAberta ? [asaAberta] : asas)
      .map(asa => ({ asa, posicao: localizar(asa) }))
      .filter(({ posicao }) => posicao)
      .sort((a, b) => b.posicao.z - a.posicao.z);
    const asa = candidatas[0];
    asaVisivel = asa?.asa;

    const visiveis = [];
    for (const botao of botoes) {
      const id = botao.dataset.ponto;
      const posicao = id === "asas" ? asa?.posicao : localizar(pontos[id]);
      const naCena = posicao && posicao.x >= 0 && posicao.x <= largura && posicao.y >= 0 && posicao.y <= altura;
      if (!posicao || (aberto && !naCena) || (cartaoEmClose && botao !== aberto)) {
        if (document.activeElement === botao) palco.focus({ preventScroll: true });
        botao.hidden = true;
        continue;
      }
      visiveis.push({ ...posicao, id, botao });
    }

    for (const ponto of visiveis) {
      const x = THREE.MathUtils.clamp(ponto.x, 60, largura - 60);
      const y = THREE.MathUtils.clamp(ponto.y, RAIO_TOQUE, altura - 48);
      const folgas = [topo - y, x - direita, y - base, esquerda - x];
      // O fio sai pelo lado da peça quando sua projeção coincide com a do corpo.
      let borda = folgas.indexOf(Math.max(...folgas));
      if (folgas[borda] < 0 && visiveis.length > 1) {
        const preferida = ponto.id === "antena" ? 2 : ponto.id === "instrumentos" ? 0 : borda;
        const livres = folgas.map((folga, i) => disponiveis[i] ? folga : -Infinity);
        if (disponiveis[preferida]) borda = preferida;
        else if (disponiveis.some(Boolean)) borda = livres.indexOf(Math.max(...livres));
      }
      ponto.x = visiveis.length > 1 && borda === 1 ? Math.max(x, direita) :
        visiveis.length > 1 && borda === 3 ? Math.min(x, esquerda) : x;
      ponto.y = visiveis.length > 1 && borda === 0 ? Math.min(y, topo) :
        visiveis.length > 1 && borda === 2 ? Math.max(y, base) : y;
      ponto.borda = borda;
      ponto.ordem = [x, y, -x, -y][borda];
      ponto.botao.style.left = `${ponto.x}px`;
      ponto.botao.style.top = `${ponto.y}px`;
      ponto.botao.hidden = false;
    }

    // Ligue vizinhos ao redor do corpo e deixe aberto o maior vão entre eles.
    visiveis.sort((a, b) => a.borda - b.borda || a.ordem - b.ordem);
    const trechos = visiveis.map((de, i) => {
      const ate = visiveis[(i + 1) % visiveis.length];
      const ateBorda = ate.borda + (i === visiveis.length - 1 ? 4 : 0);
      const percurso = [[de.x, de.y]];
      for (let borda = de.borda; borda < ateBorda; borda++) percurso.push(cantos[(borda + 1) % 4]);
      percurso.push([ate.x, ate.y]);
      const comprimento = percurso.slice(1).reduce((total, [x, y], j) =>
        total + Math.hypot(x - percurso[j][0], y - percurso[j][1]), 0);
      const caminho = percurso.map(([x, y], j) => `${j ? "L" : "M"} ${x} ${y}`).join(" ");
      return { caminho, comprimento, ativo: de.botao === aberto || ate.botao === aberto };
    });
    if (trechos.length) {
      const maior = Math.max(...trechos.map(trecho => trecho.comprimento));
      trechos.splice(trechos.findIndex(trecho => trecho.comprimento === maior), 1);
    }
    const traco = trechos.map(t => t.caminho).join(" ");
    const ativo = trechos.filter(t => t.ativo).map(t => t.caminho).join(" ");
    if (fio.getAttribute("d") !== traco) fio.setAttribute("d", traco);
    if (destaque.getAttribute("d") !== ativo) destaque.setAttribute("d", ativo);
  }

  function qualidade(intervalo) {
    janela += intervalo;
    amostras++;
    if (amostras < 30) return;
    const media = janela / amostras;
    janela = amostras = 0;
    if (media > 20.5 && dpr > .65) {
      dpr = Math.max(.65, dpr * .82);
      dimensionar();
    }
  }

  function solicitar() {
    if (!quadro && dentro && !document.hidden && !perdido) quadro = requestAnimationFrame(desenhar);
  }

  function limitar() {
    angulo.x = THREE.MathUtils.clamp(angulo.x, -1.45, 1.45);
  }

  function desenhar(agora) {
    quadro = 0;
    if (!largura || !altura) return;
    const intervalo = anterior ? agora - anterior : 1000 / 60;
    const dt = Math.min(.05, intervalo / 1000);
    anterior = agora;
    const reduzido = consulta.matches;
    const fator = reduzido || !quadroCamera.escala ? 1 : 1 - Math.exp(-dt * 12);
    if (alvo) {
      angulo.x += (alvo.x - angulo.x) * fator;
      angulo.y += (alvo.y - angulo.y) * fator;
      angulo.z += (alvo.z - angulo.z) * fator;
      if (Math.hypot(alvo.x - angulo.x, alvo.y - angulo.y, alvo.z - angulo.z) < .002) {
        Object.assign(angulo, alvo);
        alvo = null;
      }
    } else if (!gesto && !reduzido) {
      const fator = Math.exp(-dt * 5.4);
      angulo.x += velocidade.x * (1 - fator) / 5.4;
      angulo.y += velocidade.y * (1 - fator) / 5.4;
      velocidade.x *= fator;
      velocidade.y *= fator;
      limitar();
    }
    grupo.rotation.set(angulo.x, angulo.y, angulo.z, "YXZ");
    grupo.updateMatrixWorld(true);
    const aproximando = atualizarCamera(fator);
    atualizarPontos();
    const voltando = detritos.atualizar(camera, largura, altura, cursor, dt, reduzido);
    renderer.render(cena, camera);
    quadros++;
    if (!pronto) {
      pronto = true;
      reserva.hidden = true;
      gestos.hidden = false;
      palco.tabIndex = 0;
    }

    const continua = alvo || (!reduzido && aproximando) || voltando || (!gesto && Math.hypot(velocidade.x, velocidade.y) > .014);
    if (anterior && (continua || gesto?.eixo === "giro") && intervalo < 125) qualidade(intervalo);
    if (continua) solicitar();
    if (!quadro) anterior = 0;
  }

  function mirar(vista) {
    alvo = { ...vista, y: vista.y + Math.round((angulo.y - vista.y) / VOLTA) * VOLTA };
    velocidade.x = velocidade.y = 0;
    solicitar();
  }

  function medirCartao() {
    const cena = palco.getBoundingClientRect();
    const painel = cartao.getBoundingClientRect();
    faixaCartao = aberto && painel.top < cena.bottom ? {
      topo: painel.top - cena.top - MARGEM,
      direita: painel.right - cena.left + MARGEM,
    } : null;
    solicitar();
  }

  function fechar(devolver = false) {
    if (!aberto) return;
    const botao = aberto;
    aberto = null;
    asaAberta = null;
    botao.setAttribute("aria-expanded", "false");
    cartao.hidden = true;
    faixaCartao = null;
    mirar({ ...INICIAL, z: INCLINACAO });
    if (devolver) (botao.hidden ? palco : botao).focus({ preventScroll: true });
  }

  function abrir(botao, teclado) {
    if (aberto === botao) {
      fechar(teclado);
      return;
    }
    const asa = asaVisivel;
    fechar();
    aberto = botao;
    const id = botao.dataset.ponto;
    const artigo = document.getElementById(id);
    conteudo.replaceChildren(...Array.from(artigo.children, elemento => elemento.cloneNode(true)));
    cartao.hidden = false;
    botao.setAttribute("aria-expanded", "true");
    if (teclado) fecharBotao.focus({ preventScroll: true });
    medirCartao();
    const vista = VISTAS[id];
    if (id === "asas") {
      asaAberta = asa;
      mirar({ ...vista, y: vista.y * asa.lado, z: vista.z * asa.lado });
    } else {
      mirar(vista);
    }
  }

  function coordenadas(evento) {
    const area = palco.getBoundingClientRect();
    return { x: evento.clientX - area.left - palco.clientLeft, y: evento.clientY - area.top - palco.clientTop };
  }

  palco.addEventListener("pointerdown", evento => {
    if (!pronto || perdido || !evento.isPrimary || evento.button !== 0 ||
        evento.target.closest("button, .cartao")) return;
    const { x, y } = coordenadas(evento);
    gesto = { id: evento.pointerId, x, y, tempo: evento.timeStamp,
      eixo: evento.pointerType === "mouse" ? "giro" : null, toque: evento.pointerType !== "mouse" };
    velocidade.x = velocidade.y = 0;
    alvo = null;
    cursor = { x, y };
    if (!gesto.toque) palco.setPointerCapture(gesto.id);
    solicitar();
  });
  palco.addEventListener("pointermove", evento => {
    if (!pronto || perdido || !evento.isPrimary) return;
    const { x, y } = coordenadas(evento);
    if (evento.pointerType === "mouse" || gesto) cursor = { x, y };
    solicitar();
    if (!gesto || gesto.id !== evento.pointerId) return;
    const dx = x - gesto.x, dy = y - gesto.y;
    if (!gesto.eixo) {
      if (Math.hypot(dx, dy) < 7) return;
      gesto.eixo = Math.abs(dx) > Math.abs(dy) ? "giro" : "rolagem";
      if (gesto.eixo === "giro") palco.setPointerCapture(gesto.id);
    }
    if (gesto.eixo !== "giro") return;
    palco.classList.add("arrastando");
    const ganho = IMPULSO_ARRASTO / largura;
    const dt = Math.max(12, evento.timeStamp - gesto.tempo) / 1000;
    const deltaX = gesto.toque ? 0 : dy * ganho;
    const deltaY = dx * Math.PI / largura;
    angulo.x += deltaX;
    angulo.y += deltaY;
    limitar();
    const limite = valor => THREE.MathUtils.clamp(valor, -5, 5);
    if (!consulta.matches) {
      velocidade.x = velocidade.x * .36 + limite(deltaX / dt) * .64;
      velocidade.y = velocidade.y * .36 + limite(dx * ganho / dt) * .64;
    }
    gesto.x = x;
    gesto.y = y;
    gesto.tempo = evento.timeStamp;
  });

  function soltar(evento) {
    if (!gesto || gesto.id !== evento.pointerId) return;
    // A captura implícita do canvas termina quando o palco assume o arrasto.
    if (evento.type === "lostpointercapture" && evento.target !== palco) return;
    if (evento.type !== "pointerup" || evento.timeStamp - gesto.tempo > 100) {
      velocidade.x = velocidade.y = 0;
    }
    if (gesto.toque) cursor = null;
    gesto = null;
    palco.classList.remove("arrastando");
    solicitar();
  }
  for (const tipo of ["pointerup", "pointercancel", "lostpointercapture"]) {
    palco.addEventListener(tipo, soltar);
  }
  palco.addEventListener("pointerleave", () => {
    if (!gesto) cursor = null;
    solicitar();
  });
  palco.addEventListener("keydown", evento => {
    if (evento.target !== palco) return;
    const teclas = { ArrowLeft: [0, -.19], ArrowRight: [0, .19], ArrowUp: [.17, 0], ArrowDown: [-.17, 0] };
    const delta = teclas[evento.key];
    if (!delta) return;
    evento.preventDefault();
    alvo = null;
    velocidade.x = velocidade.y = 0;
    angulo.x += delta[0];
    angulo.y += delta[1];
    limitar();
    solicitar();
  });

  for (const botao of botoes) botao.addEventListener("click", evento => abrir(botao, evento.detail === 0));
  fecharBotao.addEventListener("click", () => fechar(true));
  document.addEventListener("keydown", evento => {
    if (evento.key === "Escape" && aberto) {
      evento.preventDefault();
      fechar(true);
    }
  });
  document.addEventListener("pointerdown", evento => {
    if (aberto && !cartao.contains(evento.target) && !evento.target.closest("[data-ponto]")) fechar();
  }, { capture: true });

  function parar() {
    cancelAnimationFrame(quadro);
    quadro = anterior = 0;
    velocidade.x = velocidade.y = 0;
    cursor = null;
  }
  new IntersectionObserver(([entrada]) => {
    dentro = entrada.isIntersecting;
    if (dentro) solicitar();
    else parar();
  }).observe(palco);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) parar();
    else solicitar();
  });
  consulta.addEventListener("change", () => {
    velocidade.x = velocidade.y = 0;
    solicitar();
  });

  canvas.addEventListener("webglcontextlost", evento => {
    evento.preventDefault();
    perdido = true;
    parar();
    fechar();
    interacao.hidden = gestos.hidden = true;
    reserva.hidden = false;
    palco.removeAttribute("tabindex");
  });
  canvas.addEventListener("webglcontextrestored", () => {
    perdido = pronto = false;
    interacao.hidden = false;
    solicitar();
  });

  canvas.setAttribute("aria-hidden", "true");
  visor.append(canvas);
  interacao.hidden = false;
  new ResizeObserver(dimensionar).observe(palco);
  const observarCartao = new ResizeObserver(medirCartao);
  observarCartao.observe(cartao);
  observarCartao.observe(palco);
  dimensionar();

  if (new URLSearchParams(location.search).has("prova")) {
    function caixaProjetada(id) {
      const { min, max } = medir(enquadrar(id));
      const { x, y, escala } = quadroCamera;
      return {
        x: largura / 2 + (min.x - x) / escala,
        y: altura / 2 - (max.y - y) / escala,
        width: (max.x - min.x) / escala,
        height: (max.y - min.y) / escala,
      };
    }
    const areaAsa = new THREE.Vector2();
    window.provaSonda = () => ({
      sonda: caixaProjetada("repouso"),
      peca: aberto ? caixaProjetada(aberto.dataset.ponto) : null,
      asas: asas.map(asa => ({ lado: asa.lado, largura: medir(asa.pecas).getSize(areaAsa).x / quadroCamera.escala })),
      ladoAsa: asaAberta?.lado,
      giroDesenhado: grupo.rotation.y,
      corpo: {
        esquerda: projetar(caixaCorpo.min.x, caixaCorpo.max.y).x,
        direita: projetar(caixaCorpo.max.x, caixaCorpo.max.y).x,
        topo: projetar(caixaCorpo.min.x, caixaCorpo.max.y).y,
        base: projetar(caixaCorpo.min.x, caixaCorpo.min.y).y,
      },
      escala: quadroCamera.escala,
      ...angulo, largura, altura, quadros, dpr,
      pedras: detritos.pedras.map(({ x, y, dx, dy }) => ({
        baseX: (1 + x) * largura / 2, baseY: (1 - y) * altura / 2, dx, dy,
      })),
    });
  }
}
