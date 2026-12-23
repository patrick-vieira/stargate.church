// A câmera: cada quadro é a média de N fotos tiradas em pontos diferentes da lente, do tempo e da luz.
// Isso dá, juntos e corretos: foco, borrão de movimento, sombra macia, luz de ambiente e serrilhado limpo.
import * as THREE from "./three.module.js";
const TELA = `varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }`;

export function criarMotor({ largura, altura, amostras, canvas }) {
  const r = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  r.setSize(largura, altura, false); r.outputColorSpace = THREE.LinearSRGBColorSpace;
  r.autoClear = false;
  const alvo = new THREE.WebGLRenderTarget(largura, altura, { type: THREE.HalfFloatType, samples: 0 });
  const soma = new THREE.WebGLRenderTarget(largura, altura, { type: THREE.FloatType, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  const orto = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)), telaCena = new THREE.Scene();
  quad.frustumCulled = false; telaCena.add(quad);
  const mSoma = new THREE.ShaderMaterial({ uniforms: { a: { value: alvo.texture }, p: { value: 1 } }, vertexShader: TELA, depthTest: false, depthWrite: false,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
    fragmentShader: `uniform sampler2D a; uniform float p; varying vec2 vUv; void main(){ gl_FragColor=vec4(min(texture2D(a,vUv).rgb,vec3(1.5))*p,1.); }` });
  const mFim = new THREE.ShaderMaterial({ uniforms: { a: { value: soma.texture }, esc: { value: 1 }, vinheta: { value: .22 } }, vertexShader: TELA, depthTest: false, depthWrite: false,
    fragmentShader: `uniform sampler2D a; uniform float esc,vinheta; varying vec2 vUv;
    float h(vec2 p){ return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
    void main(){ vec3 c=texture2D(a,vUv).rgb*esc; vec2 q=vUv-.5; c*=1.-vinheta*smoothstep(.12,.6,dot(q,q)*1.6);
      c=clamp(c,0.,1.); c=mix(c*12.92,1.055*pow(max(c,vec3(1e-5)),vec3(1./2.4))-.055,step(.0031308,c));
      c=mix(c,c*c*(3.-2.*c),.22); float l=dot(c,vec3(.3,.59,.11));
      c+=mix(vec3(.012,.006,.018),vec3(.010,.006,-.006),l);          // sombra violeta, luz morna
      c+=(h(floor(gl_FragCoord.xy))-.5)*.014; gl_FragColor=vec4(c,1.); }` });

  // A cena pede: cena.atualizar(tempo, centro), cena.camera, cena.lente {abertura, foco}. Opcionais: cena.cena (um passe só) ou
  // cena.passes [{ cena, camera?, esc, perto, longe, luzes }] (vários mundos, cada um na sua escala, sobre o mesmo quadro);
  // cena.obturador (número ou função do tempo, lido antes da primeira foto); cena.amostras(t), fator sobre as fotos do quadro;
  // cena.rastro(abre, fecha) e cena.foto(i), antes do quadro e de cada foto; cena.luzes(r, a, b) (num passe só); cena.exposicao(t); cena.fundo.
  function desenhar(cena, t) {
    const N = Math.round(amostras * (cena.amostras?.(t) ?? 1)), ang = 2.399963;
    r.setRenderTarget(soma); r.setClearColor(0, 1); r.clear();
    const ob = typeof cena.obturador === "function" ? cena.obturador(t) : cena.obturador ?? 1 / 48; // lido por t, antes da primeira foto: reaproveitado de um quadro para o outro, dava imagem diferente depois do corte
    cena.rastro?.(t - ob / 2, t + ob / 2);
    for (let i = 0; i < N; i++) {
      cena.foto?.(i);
      const f = (i + .5) / N, tq = (i * .618034) % 1, a = i * ang, raio = Math.sqrt(f);
      const lx = Math.cos(a) * raio, ly = Math.sin(a) * raio;
      cena.atualizar(t + (tq - .5) * ob, t);
      // Cada passe é um mundo na sua escala (metros da nave, dezenas de metros dos asteroides), visto pela mesma lente.
      const p1 = cena.camera.position.clone();
      const jx = ((i * .7548777 % 1) - .5) * 2 / largura, jy = ((i * .5698403 % 1) - .5) * 2 / altura;
      (cena.passes ?? [{ cena: cena.cena, camera: cena.camera, luzes: cena.luzes }]).forEach((ps, j) => {
        const esc = ps.esc ?? 1, cam = ps.camera ?? cena.camera; if (!ps.camera) cam.position.copy(p1);
        if (ps.perto != null) { cam.near = ps.perto; cam.far = ps.longe; } cam.updateMatrixWorld();
        const e = cam.matrixWorld.elements, ox = lx * cena.lente.abertura / esc, oy = ly * cena.lente.abertura / esc, d = cena.lente.foco / esc;
        cam.position.x += e[0]*ox + e[4]*oy; cam.position.y += e[1]*ox + e[5]*oy; cam.position.z += e[2]*ox + e[6]*oy;
        cam.updateProjectionMatrix(); const P = cam.projectionMatrix.elements; P[8] = -P[0] * ox / d + jx; P[9] = -P[5] * oy / d + jy;
        cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert(); cam.updateMatrixWorld();
        ps.luzes?.(r, (i * .7548777 + .31) % 1, (i * .5698403 + .17) % 1);
        r.setRenderTarget(alvo); r.setClearColor(cena.fundo ?? 0x223038, 1); j ? r.clearDepth() : r.clear(); r.render(ps.cena, cam);
      });
      quad.material = mSoma; mSoma.uniforms.p.value = 1 / N; r.setRenderTarget(soma); r.render(telaCena, orto);
    }
    mFim.uniforms.esc.value = cena.exposicao?.(t) ?? 1; quad.material = mFim; r.setRenderTarget(null); r.render(telaCena, orto);
  }
  return { renderer: r, desenhar };
}
