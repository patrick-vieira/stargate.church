// A matéria única do filme: papel rasgado e cartão. Mais a luz: um sol e um céu, os dois com sombra em dois alcances (perto da câmera e corpo inteiro).
import * as THREE from "../../motor/three.module.js";
import { sorteio } from "../../motor/base.mjs";
const V = (...v) => ({ value: new THREE.Vector3(...v) }), n1 = v => ({ value: v }), M4 = () => ({ value: new THREE.Matrix4() });
// Valores que valem para tudo. O que é da sombra de cada astro fica em outro grupo (ver «luzes»).
export const GERAL = { kCor: V(1.42,1.27,1.05), cCor: V(.125,.150,.200), base: V(.022,.026,.036), kDir: V(0,0,1), cDir: V(0,0,1), uT: n1(0), uPapel: n1(null), uOlho: V(), uPix: n1(.001), uVP0: M4(), uVP1: M4(), uTela: { value: new THREE.Vector2(1920,1080) }, uSorte: n1(0) };
const grupoSombra = () => ({ kMapa: n1(null), kLonge: n1(null), cMapa: n1(null), cLonge: n1(null), kMat: M4(), kMatL: M4(), cMat: M4(), cMatL: M4(), tk: n1(new THREE.Vector3()), tkL: n1(new THREE.Vector3()), tc: n1(new THREE.Vector3()), tcL: n1(new THREE.Vector3()) });

// Papel em dois canais: R = fibra (desenho do papel), G = amassado em planos, que se repete sem emenda.
export function papel(fibra) { const n = 1024, c = fibra.image, d = c.getContext("2d").getImageData(0,0,n,n).data, s = sorteio(31), m = 22, pts = Array.from({ length: m*m }, (_, i) => [(i%m+.5+(s()-.5)*.85)/m, (Math.floor(i/m)+.5+(s()-.5)*.85)/m, s(), (s()-.5)*7, (s()-.5)*7]), o = new Uint8Array(n*n*4);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const u = x/n, v = y/n, gx = Math.floor(u*m), gy = Math.floor(v*m); let h = 9; for (let a = -2; a < 3; a++) for (let b = -2; b < 3; b++) { const X = gx+a, Y = gy+b, p = pts[((Y%m)+m)%m*m+((X%m)+m)%m], dx = u-p[0]-Math.floor(X/m), dy = v-p[1]-Math.floor(Y/m); h = Math.min(h, p[2]*.55+Math.hypot(dx,dy)*m*.62+(dx*p[3]+dy*p[4])*.8); } const i = (y*n+x)*4; o[i] = d[i]; o[i+1] = Math.max(0,Math.min(255,h*190)); o[i+3] = 255; }
  const t = new THREE.DataTexture(o,n,n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 16; t.needsUpdate = true; return t; }

const COMUM = `uniform float uT; varying vec3 vMundo,vRest,vCor; varying float vMi;`;
const GIRA = `vec3 qr(vec4 q, vec3 v){ return v+2.*cross(q.xyz,cross(q.xyz,v)+q.w*v); } vec3 gira(vec3 v, vec3 k, float a){ float c=cos(a),s=sin(a); return v*c+cross(k,v)*s+k*dot(k,v)*(1.-c); }
  attribute vec2 aF; attribute vec3 aT,aE,aK; attribute vec4 aQ; void veste(vec3 l){ vCor=aF.y>1.5?vec3(.396,.078,.040)*.9:mix(aK*aF.x,aK*1.12+vec3(.09,.082,.066),min(aF.y,1.)*.85); vMi=min(aF.y,1.)*(aF.y>1.5?0.:1.); vRest=l+fract(aT*7.3)*3.; }`;
const FIM = `gl_Position=projectionMatrix*viewMatrix*vec4(vMundo,1.);`;
const VERT = {
  pele: `attribute vec4 aC; void main(){ vCor=aC.rgb*aC.rgb; vMi=aC.a; vRest=position; vMundo=(modelMatrix*vec4(position,1.)).xyz; ${FIM} }`,
  pedra: GIRA + `void main(){ vec3 l=qr(aQ,position*aE); veste(l); vMundo=(modelMatrix*vec4(aT+l,1.)).xyz; ${FIM} }`,
  // o que se solta: velocidade constante, giro constante. Antes da hora marcada, não existe.
  solta: GIRA + `uniform float uT0,uSome; attribute vec3 aV; attribute vec4 aG; void main(){ vec3 l=qr(aQ,position*aE); veste(l); float u=uT-uT0; if(uSome>.5&&u<0.) l*=0.; vMundo=aT+aV*(uSome>.5?max(u,0.):u)+gira(l,aG.xyz,aG.w*u); ${FIM} }`,
  // linha: tubo de espessura constante na tela. Puxada um pouco para a câmera, nenhum pedrisco a corta; o outro lado do astro ainda a esconde.
  linha: `uniform float uCab,uPx,uRaio,uTraco,uFolga,uPix; uniform vec3 uTinta,uOlho; attribute vec3 aN,aL; attribute vec2 aS; varying float vS,vF; void main(){ vec3 p=(modelMatrix*vec4(position,1.)).xyz; float dist=distance(uOlho,p), r=max(uRaio,uPx*.5*uPix*dist); vS=aS.x; float f=fract(aS.x*max(uTraco,1.)); vF=f;
    if(uTraco>0.){ float b=min(f,.58-f); r*=b>0.?sqrt(1.-pow(1.-min(b/.035,1.),2.)):0.; }
    vec3 e=mat3(modelMatrix)*(aN*cos(aS.y)+aL*sin(aS.y)); vMundo=p+e*r; vRest=vec3(aS.x*9.,aS.y*.16,0.); vCor=uTinta*(uTraco>0.?1.:1.+.16*sin(aS.y*2.+aS.x*1500.)); vMi=0.;
    ${FIM} vec4 q=projectionMatrix*viewMatrix*vec4(vMundo+(uOlho-vMundo)*min(.5,uFolga/dist),1.); gl_Position.z=q.z/q.w*gl_Position.w; }` };
const LUZ = `uniform sampler2D kMapa,kLonge,cMapa,cLonge,uPapel; uniform mat4 kMat,kMatL,cMat,cMatL; uniform vec3 kDir,cDir,kCor,cCor,base,tk,tkL,tc,tcL;
float bus(sampler2D m, vec2 u, float z, float tx){ vec2 g=u/tx-.5, f=fract(g), o=(floor(g)+.5)*tx; return mix(mix(step(z,texture2D(m,o).r),step(z,texture2D(m,o+vec2(tx,0.)).r),f.x),mix(step(z,texture2D(m,o+vec2(0.,tx)).r),step(z,texture2D(m,o+vec2(tx)).r),f.x),f.y); }
float som(sampler2D m, mat4 M, vec3 t, sampler2D mL, mat4 ML, vec3 tL, vec3 p, vec3 n, float af){ vec3 c=(M*vec4(p+n*t.y*af,1.)).xyz*.5+.5; vec2 d=abs(c.xy-.5); if(max(d.x,d.y)<.495) return bus(m,c.xy,c.z-t.z,t.x);
  c=(ML*vec4(p+n*tL.y*af,1.)).xyz*.5+.5; d=abs(c.xy-.5); return max(d.x,d.y)<.495?bus(mL,c.xy,c.z-tL.z,tL.x):1.; }
vec2 pa(vec3 p, float e, vec3 n){ p*=e; return texture2D(uPapel,p.xy).rg*n.z+texture2D(uPapel,p.yz).rg*n.x+texture2D(uPapel,p.zx).rg*n.y; }`;
export function material(tipo, sombra, extra = {}) { const linha = tipo === "linha", vs = COMUM + VERT[tipo], corte = linha ? "if(vS>uCab||(uTraco>0.&&vF>.58)) discard;" : "", decl = linha ? "varying float vS,vF; uniform float uCab,uTraco;" : "", uniforms = { ...GERAL, ...sombra, ...extra };
  const faz = fs => new THREE.ShaderMaterial({ uniforms, vertexShader: vs, side: THREE.DoubleSide, fragmentShader: COMUM + decl + fs });
  return { cor: faz(LUZ + `void main(){ ${corte}
      vec3 sx=dFdx(vMundo), sy=dFdy(vMundo), ng=normalize(cross(sx,sy)); if(dot(ng,cameraPosition-vMundo)<0.) ng=-ng;
      vec3 w=abs(normalize(cross(dFdx(vRest),dFdy(vRest))+1e-14)); w=pow(w,vec3(5.)); w/=w.x+w.y+w.z; float dist=distance(cameraPosition,vMundo), lg=smoothstep(.15,1.6,dist);
      vec2 a=pa(vRest,.55,w), b=pa(vRest+1.7,2.7,w), c=pa(vRest+3.1,12.3,w), e=pa(vRest+.3,41.,w); float m=pa(vRest+.7,.13,w).r;
      // relevo: de longe, a trama larga; de perto ela some e entram os planos do amassado e a fibra curta
      float h=a.x*.020*lg+b.x*mix(.0012,.0070,lg)+c.x*mix(.00060,.0019,lg)+e.x*.00017+(b.y*.0042+c.y*.0012)*mix(1.,.5,lg);
      vec3 r1=cross(sy,ng), r2=cross(ng,sx); float dt=dot(sx,r1); vec3 g=sign(dt)*(dFdx(h)*r1+dFdy(h)*r2); float l1=length(g)/max(abs(dt),1e-14); g*=min(1.,1.1/max(l1,1e-5)); vec3 n=normalize(abs(dt)*ng-g);
      float mi=smoothstep(.30,.62,vMi+(c.x-.5)*.9+(b.x-.5)*.5)*step(.02,vMi);
      vec3 cor=vCor*(1.+(a.x-.5)*.45*lg+(b.x-.5)*mix(.22,.40,lg)+(c.x-.5)*mix(.42,.36,lg)+(e.x-.5)*.40*(1.-lg)+(m-.5)*.7); cor=mix(cor,cor*1.10+vec3(.03,.026,.018),mi);
      ${linha ? "n=ng; cor=vCor;" : ""}
      float k=dot(n,kDir), kg=dot(ng,kDir), q=dot(n,cDir), sk=kg>0.?som(kMapa,kMat,tk,kLonge,kMatL,tkL,vMundo,ng,1.6):0., sc=som(cMapa,cMat,tc,cLonge,cMatL,tcL,vMundo,ng,2.);
      ${linha ? "k=.55+.45*k; sk=mix(.75,1.,sk); sc=1.;" : ""}
      vec3 l=kCor*max(k,0.)*sk+cCor*max(q,0.)*2.*sc+base; l+=kCor*vec3(1.,.72,.5)*max(-k,0.)*mi*.08; gl_FragColor=vec4(cor*l,1.); }`),
    prof: faz(`void main(){ ${corte} gl_FragColor=vec4(1.); }`) }; }
// Poeira: cada grão é uma cápsula esticada entre onde ele estava ao abrir e ao fechar o obturador. O rastro sai contínuo, não pontilhado.
export function materialPoeira(sombra, extra) { return new THREE.ShaderMaterial({ uniforms: { ...GERAL, ...sombra, ...extra }, side: THREE.DoubleSide,
  vertexShader: `uniform float uT0,uSome,uT,uAbre,uFecha,uPix,uMaxPx,uSorte; uniform mat4 uVP0,uVP1; uniform vec2 uTela; attribute vec4 aP; attribute vec4 aV; varying vec2 vQ; varying float vL,vA; varying vec3 vMundo;
    void main(){ float u=uT-uT0; vMundo=aP.xyz+aV.xyz*(uSome>.5?max(u,0.):u); vec4 a=uVP0*vec4(aP.xyz+aV.xyz*(uAbre-uT0),1.), b=uVP1*vec4(aP.xyz+aV.xyz*(uFecha-uT0),1.), c=projectionMatrix*viewMatrix*vec4(vMundo,1.);
      if(a.w<.01||b.w<.01||c.w<.01||(uSome>.5&&u<=0.)){ gl_Position=vec4(9.,9.,9.,1.); return; } vec2 A=a.xy/a.w*uTela*.5, B=b.xy/b.w*uTela*.5, D=B-A; float L=length(D), r=max(aP.w/(uPix*c.w),.55), k=min(L,uMaxPx); vec2 x=L>.01?D/L:vec2(1.,0.), y=vec2(-x.y,x.x), M=(A+B)*.5;
      // o brilho se reparte pelo rastro: o grão aparece numa parte das fotos, sempre inteiro
      float parte=2.*r/(2.*r+k); if(fract(aV.w+uSorte)>max(parte,.18)){ gl_Position=vec4(9.,9.,9.,1.); return; }
      vL=k*.5/r; vA=aV.w; vQ=vec2(position.x*(vL+1.),position.y); gl_Position=vec4((M+x*vQ.x*r+y*vQ.y*r)/(uTela*.5)*c.w,c.z,c.w); }`,
  fragmentShader: LUZ + `varying vec2 vQ; varying float vL,vA; varying vec3 vMundo; void main(){ vec2 q=vec2(max(abs(vQ.x)-vL,0.),vQ.y); if(dot(q,q)>1.) discard; float s=som(kMapa,kMat,tk,kLonge,kMatL,tkL,vMundo,kDir,1.); gl_FragColor=vec4(vec3(.56,.54,.49)*(.55+.45*fract(vA*37.))*(kCor*.62*s+cCor+base),1.); }` }); }
export function veste(g, m, nome = "") { const x = new THREE.Mesh(g, m.cor); x.userData = { cor: m.cor, prof: m.prof }; x.frustumCulled = false; x.name = nome; return x; }

// Luz: cada astro tem o seu par de mapas. «perto» segue a câmera; «longe» cobre o corpo todo. Nada muda de brilho com a distância.
export function luzes(cena, { mapa = 3072, meia = 2.6, doisAlcances = true } = {}) {
  const s = grupoSombra(), faz = m => { const t = new THREE.WebGLRenderTarget(m, m, { format: THREE.RedFormat, type: THREE.UnsignedByteType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); t.depthTexture = new THREE.DepthTexture(m, m, THREE.UnsignedIntType); t.depthTexture.minFilter = t.depthTexture.magFilter = THREE.NearestFilter; return { m, t, c: new THREE.OrthographicCamera(-1,1,1,-1,1,9) }; };
  const kL = faz(mapa), cL = faz(mapa/2), k = doisAlcances ? faz(mapa) : kL, c = doisAlcances ? faz(mapa/2) : cL, f = { sombra: s, centro: new THREE.Vector3(), alvo: new THREE.Vector3(), raio: meia, meia, membros: () => [] };
  const tira = (r, l, alvo, R, dir, mapaU, mat, tU) => { const H = meia*1.35+R*.2; Object.assign(l.c, { left: -R, right: R, top: R, bottom: -R, near: 1, far: 1+2*H }); l.c.position.copy(alvo).addScaledVector(dir, 1+H); l.c.up.set(...(Math.abs(dir.y) < .9 ? [0,1,0] : [1,0,0])); l.c.updateProjectionMatrix(); l.c.lookAt(alvo); l.c.updateMatrixWorld(); mat.value.multiplyMatrices(l.c.projectionMatrix, l.c.matrixWorldInverse); const p = 2*R/l.m; tU.value.set(1/l.m, p, p*.8/(2*H)); mapaU.value = null; r.setRenderTarget(l.t); r.clear(); r.render(cena, l.c); mapaU.value = l.t.depthTexture; };
  f.tira = r => { const meus = new Set(f.membros()), todos = []; cena.traverse(m => { if (m.isMesh || m.isPoints) todos.push([m,m.visible,m.material]); }); for (const [m] of todos) { if (meus.has(m) && m.userData.prof) m.material = m.userData.prof; else m.visible = false; }
    const K = GERAL.kDir.value, C = GERAL.cDir.value; tira(r,kL,f.centro,meia,K,s.kLonge,s.kMatL,s.tkL); tira(r,cL,f.centro,meia,C,s.cLonge,s.cMatL,s.tcL);
    if (doisAlcances && f.raio < meia*.98) { tira(r,k,f.alvo,f.raio,K,s.kMapa,s.kMat,s.tk); tira(r,c,f.alvo,f.raio,C,s.cMapa,s.cMat,s.tc); } else for (const x of ["k","c"]) { s[x+"Mapa"].value = s[x+"Longe"].value; s[x+"Mat"].value.copy(s[x+"MatL"].value); s["t"+x].value.copy(s["t"+x+"L"].value); }
    for (const [m,v,mat] of todos) { m.visible = v; m.material = mat; } };
  return f; }
// A cada foto o sol e o céu saem de um ponto um pouco diferente: a média é a sombra macia.
const v = new THREE.Vector3(), eixos = d => { const z = new THREE.Vector3(...d).normalize(), u = new THREE.Vector3(Math.abs(z.z) < .9 ? 0 : 1, 0, Math.abs(z.z) < .9 ? 1 : 0).cross(z).normalize(); return [z, u, z.clone().cross(u)]; };
export function sorteiaLuz(sol, ceu, a, b) { const g = a*6.2832, K = eixos(sol), C = eixos(ceu), q = Math.sqrt(b)*.050, z = Math.sqrt(1-b*.93), w = Math.sqrt(b*.93);
  GERAL.kDir.value.copy(v.copy(K[0]).addScaledVector(K[1],Math.cos(g)*q).addScaledVector(K[2],Math.sin(g)*q).normalize()); GERAL.cDir.value.copy(v.set(0,0,0).addScaledVector(C[0],z).addScaledVector(C[1],Math.cos(g)*w).addScaledVector(C[2],Math.sin(g)*w).normalize()); }
