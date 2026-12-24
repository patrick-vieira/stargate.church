import * as THREE from "three";
import { criarNave } from "./nave.mjs";
import { criarDetritos } from "./detritos.mjs";

const INICIAL = { x: .43, y: -.32 };
const VISTAS = {
  antena: { x: .30, y: -.13 },
  instrumentos: { x: 1.08, y: -.32 },
  asas: { x: .50, y: -.57 },
};
const DESLOCAMENTOS = {
  antena: [26, 54],
  instrumentos: [-31, -55],
  asas: [5, -44],
};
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
  cena.add(principal, recorte, new THREE.HemisphereLight("#d5e1f5", "#463450", 1.3));
  const { grupo, pontos } = criarNave();
  cena.add(grupo);
  const detritos = criarDetritos(cena);

  const interacao = palco.querySelector(".interacao");
  const visor = palco.querySelector(".visor");
  const fio = palco.querySelector(".fio path");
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
  const projecao = new THREE.Vector3();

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
  const angulo = { ...INICIAL };
  const velocidade = { x: 0, y: 0 };

  function dimensionar() {
    largura = palco.clientWidth;
    altura = palco.clientHeight;
    if (!largura || !altura) return;
    const larguraCena = Math.max(12.4, largura / altura * 4.75);
    camera.right = larguraCena / 2;
    camera.left = -camera.right;
    camera.top = camera.right * altura / largura;
    camera.bottom = -camera.top;
    camera.position.y = largura < 600 ? -.32 : -.08;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    renderer.setPixelRatio(dpr);
    renderer.setSize(largura, altura, false);
    solicitar();
  }

  function atualizarPontos() {
    const visiveis = [];
    for (const botao of botoes) {
      const id = botao.dataset.ponto;
      const ponto = pontos[id];
      posicao.copy(ponto.posicao).applyMatrix4(ponto.peca.matrixWorld);
      normal.copy(ponto.normal).transformDirection(ponto.peca.matrixWorld);
      ray.set(posicao, frente);
      const coberto = normal.dot(frente) < .13 ||
        (id !== "instrumentos" && ray.intersectObject(barreira, false).length > 0);
      projecao.copy(posicao).project(camera);
      const ax = (projecao.x + 1) * largura / 2;
      const ay = (1 - projecao.y) * altura / 2;
      if (coberto || Math.abs(projecao.x) > .96 || Math.abs(projecao.y) > .94) {
        if (document.activeElement === botao) palco.focus({ preventScroll: true });
        botao.hidden = true;
        continue;
      }
      const [dx, dy] = DESLOCAMENTOS[id];
      const x = THREE.MathUtils.clamp(ax + dx, 26, largura - 26);
      const y = THREE.MathUtils.clamp(ay + dy, 26, altura - 47);
      botao.style.left = `${x}px`;
      botao.style.top = `${y}px`;
      botao.hidden = false;
      visiveis.push({ x, y, ax, ay });
    }

    const [primeiro, ...resto] = visiveis;
    let traco = "";
    if (primeiro) {
      const { x, y } = primeiro;
      const entrada = Math.max(0, x - largura * .22);
      traco = `M ${entrada} ${Math.min(altura - 8, y + 95)} Q ${entrada + 45} ${y + 100} ${x} ${y}`;
      let de = primeiro;
      for (const ate of resto) {
        const meio = (de.x + ate.x) / 2;
        traco += ` C ${meio} ${de.y - 34}, ${meio} ${ate.y + 20}, ${ate.x} ${ate.y}`;
        de = ate;
      }
      for (const ponto of visiveis) {
        traco += ` M ${ponto.x} ${ponto.y} Q ${ponto.x} ${ponto.ay} ${ponto.ax} ${ponto.ay}`;
      }
    }
    fio.setAttribute("d", traco);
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
    if (alvo) {
      const fator = reduzido ? 1 : 1 - Math.exp(-dt * 9);
      angulo.x += (alvo.x - angulo.x) * fator;
      angulo.y += (alvo.y - angulo.y) * fator;
      if (Math.hypot(alvo.x - angulo.x, alvo.y - angulo.y) < .002) {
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
    grupo.rotation.set(angulo.x, angulo.y, .10, "YXZ");
    grupo.updateMatrixWorld(true);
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

    const continua = alvo || voltando || (!gesto && Math.hypot(velocidade.x, velocidade.y) > .014);
    if (anterior && (continua || gesto?.eixo === "giro") && intervalo < 125) qualidade(intervalo);
    if (continua) solicitar();
    if (!quadro) anterior = 0;
  }

  function fechar(devolver = false) {
    if (!aberto) return;
    const botao = aberto;
    aberto = null;
    botao.setAttribute("aria-expanded", "false");
    cartao.hidden = true;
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
    const vista = VISTAS[id];
    alvo = { x: vista.x, y: vista.y + Math.round((angulo.y - vista.y) / VOLTA) * VOLTA };
    velocidade.x = velocidade.y = 0;
    solicitar();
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
  });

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
  dimensionar();

  if (new URLSearchParams(location.search).has("prova")) {
    window.provaSonda = () => ({
      ...angulo, largura, altura, quadros, dpr,
      pedras: detritos.pedras.map(({ x, y, dx, dy }) => ({
        baseX: (1 + x) * largura / 2, baseY: (1 - y) * altura / 2, dx, dy,
      })),
    });
  }
}
