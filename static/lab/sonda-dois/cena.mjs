import * as THREE from "three";
import { criarNave } from "./nave.mjs";
import { criarDetritos } from "./detritos.mjs";

const INICIAL = { x: .43, y: -.32 };
const VISTAS = {
  antena: { x: .23, y: -.16, z: .10 },
  instrumentos: { x: .98, y: -.05, z: .10 },
  asas: { x: .25, y: -.86, z: .04 },
};
const INCLINACAO = .10;
const MARGEM = 22;
const ESPACO_ROTULOS = 77;
const VOLTA = Math.PI * 2;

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
  const quadroCamera = { escala: 0, x: 0, y: 0 };
  let faixaCartao = null;

  // O corpo encobre âncoras que ficam no outro lado. A orientação da face cobre
  // também o verso do painel e o do prato, cujas âncoras ficam dentro da maquete.
  const barreira = new THREE.Mesh(new THREE.BoxGeometry(1.59, 1.7, 1.59));
  grupo.add(barreira);
  barreira.visible = false;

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

  function atualizarCamera(fator) {
    let escala = Math.max(12.9 / largura, 2.8 / (altura - ESPACO_ROTULOS - MARGEM));
    let x = 0;
    let y = .08 + 20 * escala;
    if (aberto) {
      const { min, max } = medir(enquadramentos[aberto.dataset.ponto]);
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

  function atualizarPontos() {
    const visiveis = [];
    for (const [indice, botao] of botoes.entries()) {
      const id = botao.dataset.ponto;
      const ponto = pontos[id];
      posicao.copy(ponto.posicao).applyMatrix4(ponto.peca.matrixWorld);
      normal.copy(ponto.normal).transformDirection(ponto.peca.matrixWorld);
      ray.set(posicao, frente);
      const coberto = normal.dot(frente) < .13 ||
        (id !== "instrumentos" && ray.intersectObject(barreira, false).length > 0);
      if (coberto && botao !== aberto) {
        if (document.activeElement === botao) palco.focus({ preventScroll: true });
        botao.hidden = true;
        continue;
      }
      botao.hidden = false;
      visiveis.push({ x: largura * (1 + indice * 2) / 6, ativo: botao === aberto });
    }

    let traco = "";
    let ativo = "";
    for (const [indice, ponto] of visiveis.entries()) {
      if (indice === 0) traco = `M ${ponto.x} 27`;
      else {
        const anterior = visiveis[indice - 1];
        traco += ` Q ${(anterior.x + ponto.x) / 2} 13 ${ponto.x} 27`;
      }
      if ((ponto.ativo && indice > 0) || (indice === 1 && visiveis[0].ativo)) ativo = traco;
    }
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
    fechar();
    aberto = botao;
    const id = botao.dataset.ponto;
    const artigo = document.getElementById(id);
    conteudo.replaceChildren(...Array.from(artigo.children, elemento => elemento.cloneNode(true)));
    cartao.hidden = false;
    botao.setAttribute("aria-expanded", "true");
    if (teclado) fecharBotao.focus({ preventScroll: true });
    medirCartao();
    mirar(VISTAS[id]);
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
    const ganho = 4.9 / largura;
    const dt = Math.max(12, evento.timeStamp - gesto.tempo) / 1000;
    const deltaX = gesto.toque ? 0 : dy * ganho;
    const deltaY = dx * ganho;
    angulo.x += deltaX;
    angulo.y += deltaY;
    limitar();
    const limite = valor => THREE.MathUtils.clamp(valor, -5, 5);
    if (!consulta.matches) {
      velocidade.x = velocidade.x * .36 + limite(deltaX / dt) * .64;
      velocidade.y = velocidade.y * .36 + limite(deltaY / dt) * .64;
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
      const { min, max } = medir(enquadramentos[id]);
      const { x, y, escala } = quadroCamera;
      return {
        x: largura / 2 + (min.x - x) / escala,
        y: altura / 2 - (max.y - y) / escala,
        width: (max.x - min.x) / escala,
        height: (max.y - min.y) / escala,
      };
    }
    window.provaSonda = () => ({
      sonda: caixaProjetada("repouso"),
      peca: aberto ? caixaProjetada(aberto.dataset.ponto) : null,
      escala: quadroCamera.escala,
      ...angulo, largura, altura, quadros, dpr,
      pedras: detritos.pedras.map(({ x, y, dx, dy }) => ({
        baseX: (1 + x) * largura / 2, baseY: (1 - y) * altura / 2, dx, dy,
      })),
    });
  }
}
