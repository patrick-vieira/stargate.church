// Papel: textura de fibra feita por semente, e o material fosco que dobra, amassa, rasga e voa.
import * as THREE from "./three.module.js";
import { sorteio } from "./base.mjs";

export function texturaPapel(semente = 7, n = 1024) {
  const s = sorteio(semente), c = new OffscreenCanvas(n, n), g = c.getContext("2d");
  g.fillStyle = "#808080"; g.fillRect(0, 0, n, n);
  const volta = (x, y, m, f) => { for (const dx of [-n, 0, n]) for (const dy of [-n, 0, n]) if (x+dx > -m && x+dx < n+m && y+dy > -m && y+dy < n+m) { g.setTransform(1,0,0,1,x+dx,y+dy); f(); } };
  for (let i = 0; i < 420; i++) { const x = s()*n, y = s()*n, r = 30 + s()*120, k = s() > .5 ? 255 : 0, a = .035;
    volta(x, y, r, () => { const q = g.createRadialGradient(0,0,0,0,0,r); q.addColorStop(0, `rgba(${k},${k},${k},${a})`); q.addColorStop(1, `rgba(${k},${k},${k},0)`); g.fillStyle = q; g.fillRect(-r,-r,2*r,2*r); }); }
  for (let i = 0; i < 9000; i++) { const x = s()*n, y = s()*n, a = s()*6.28, l = 8 + s()*34, b = (s()-.5)*16, k = s() > .5 ? 255 : 0, o = .05 + s()*.13, w = .6 + s()*1.3;
    volta(x, y, 50, () => { g.rotate(a); g.strokeStyle = `rgba(${k},${k},${k},${o})`; g.lineWidth = w; g.beginPath(); g.moveTo(-l/2,0); g.quadraticCurveTo(0,b,l/2,0); g.stroke(); }); }
  g.setTransform(1,0,0,1,0,0); const im = g.getImageData(0,0,n,n), d = im.data;
  for (let i = 0; i < d.length; i += 4) { const v = d[i] + (s()-.5)*26; d[i] = d[i+1] = d[i+2] = v; }
  g.putImageData(im,0,0);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.colorSpace = THREE.NoColorSpace; return t;
}

const DEFORMA = `
uniform float uS,uT; uniform vec3 uH; uniform float uRaio,uForca;
attribute vec3 aPiv,aVel,aEixo,aDir; attribute vec4 aDad; varying vec3 vRest; varying vec3 vCor; attribute vec3 aCor;
float tri(float x){ return abs(fract(x)-.5)*2.; }
float vinco(vec3 p){ return (tri(dot(p,vec3(1.9,.7,1.1)))+tri(dot(p,vec3(-.9,2.3,.6)))+tri(dot(p,vec3(1.1,-1.3,2.1)))+tri(dot(p,vec3(-2.7,-1.1,1.7))*.8))*.25; }
vec3 gira(vec3 v, vec3 k, float a){ float c=cos(a),s=sin(a); return v*c+cross(k,v)*s+k*dot(k,v)*(1.-c); }
// O corpo: afunda no golpe, amassa em vincos, levanta a borda e deixa a onda correr folha a folha.
vec3 corpo(vec3 p, vec3 dir){
  if(uS<=0.) return p; vec3 q=p-uH; float d=length(q)+1e-4;
  float u=uS-d/5.5, am=exp(-d*.55)*uForca;
  if(u>0.){ float f=dot(p,dir)*5.; p+=dir*.17*am*sin(17.*u+f)*exp(-2.5*u)*smoothstep(0.,.05,u);
    p+=(q/d)*vec3(.16,.16,.06)*am*exp(-7.*u)*sin(min(u*30.,3.1416)); }
  float w=smoothstep(uRaio*1.5,0.,d), e=1.-exp(-uS*26.);
  p+=vec3(-.34,-.02,-.05)*w*w*e*uForca;
  p+=(vinco(p*1.3)-.5)*vec3(.12,.12,.42)*w*e*uForca*(.85+.15*exp(-2.*uS));
  float l=1.-exp(-3.2*uS)*cos(6.*uS); p+=(dir*.42+vec3(.10,0.,0.))*w*w*l*(.6+.8*vinco(p.yzx*.7+dir*p.z))*uForca;
  return p; }
vec3 deforma(vec3 p){
  float tipo=aDad.w;
  if(tipo<.5) return corpo(p,aDir);
  if(tipo<1.5){ // pedra pousada: pula quando a onda chega e volta a assentar
    vec3 base=corpo(aPiv,aDir)-aPiv; float d=length(aPiv-uH), u=uS-d/5.5, h=0., k=0.;
    if(u>0.){ float v=1.5*exp(-d*.55)*aDad.x*uForca, g=1.15, T=2.*v/g; k=clamp(u/T,0.,1.); h=v*u-.5*g*u*u; if(u>T){ float b=u-T, v2=v*.32, T2=2.*v2/g; h=b<T2? v2*b-.5*g*b*b:0.; } h=max(h,0.); }
    return aPiv+base+aDir*h+aVel*k*.25*uForca+gira(p-aPiv,aEixo,aDad.y*k); }
  if(tipo<3.5){ // lasca ou poeira: segue a folha, descola, dobra, gira e perde fôlego
    float l=uS-aDad.x; vec3 q=tipo<2.5?corpo(p,aDir):p; if(l<=0.) return tipo>2.5?aPiv:q;
    vec3 b=tipo<2.5?corpo(aPiv,aDir):aPiv, m=p-aPiv; float s=tipo>2.5?smoothstep(0.,.10,l):1.;
    float n=dot(m,m); m+=aDir*n*aDad.z*(1.-exp(-6.*l))*(1.+.35*sin(5.*l+aDad.y*7.)*exp(-.6*l));
    float a=aDad.y*((1.-exp(-1.6*l))*.55+.26*l); m=gira(m,aEixo,a)*s;
    vec3 x=aVel*((1.-exp(-2.1*l))/2.1+.27*l); vec3 c=b+x; c-=normalize(c+vec3(1e-3))*.006*l*l;
    return mix(q,c+m,smoothstep(0.,.05,l)); }
  if(tipo<4.5){ vec3 c=aPiv+aVel*uT+.12*sin(uT*.5+aPiv.zxy*3.)+vec3(.9,.12,.1)*smoothstep(0.,1.,uS)*(1.-exp(-1.3*max(uS,0.)))*exp(-length(aPiv-uH)*.28)*aDad.x; return c+gira(p-aPiv,aEixo,aDad.y*uT+aDad.z); }
  // língua de papel: nasce enrolada na cratera e desenrola, com a ponta ainda em caracol
  float l=uS-aDad.x; if(l<=0.) return aPiv; float L=length(aVel); vec3 D=aVel/L, N=normalize(cross(aEixo,D)), A=cross(D,N);
  float g=(1.-exp(-2.3*l))*(1.-.10*exp(-1.1*l)*sin(5.*l))*.80+.17*(1.-exp(-.35*l)), k=aDad.z*(.35+.95*(1.-exp(-.42*l))+.13*sin(1.5*l+aDad.y)), at=p.x*L, ab=min(at,g*L), rr=.06+.09*g*min(L*.6,1.2);
  vec3 o=D*(abs(k)<1e-3?ab:sin(k*ab)/k)+N*(abs(k)<1e-3?0.:(1.-cos(k*ab))/k); vec3 T=D*cos(k*ab)+N*sin(k*ab), M=-D*sin(k*ab)+N*cos(k*ab);
  float ro=max(at-ab,0.), fi=0.; if(ro>0.){ fi=ro/rr; fi=min(fi,2.6+4.*(1.-exp(-ro*2.))); o+=T*rr*sin(fi)+M*rr*(1.-cos(fi)); }
  vec3 nn=-T*sin(fi)+M*cos(fi); float s=smoothstep(0.,.08,l);
  vec3 solta=vec3(0.); if(aDad.y<0.){ float l2=max(l-1.1+aDad.y*.12,0.); solta=D*.20*(l2-(1.-exp(-l2))); }
  return aPiv+solta+(o+A*p.y*mix(.35,1.,smoothstep(0.,.6,l))+nn*(p.z+p.y*p.y*.9))*s; }
`;
// Luz comum a todos os materiais: chave morna do alto à esquerda, céu frio em volta, rebatimento de baixo.
export const LUZ = { kDir: { value: new THREE.Vector3(0, 0, 1) }, cDir: { value: new THREE.Vector3(0, 0, 1) }, kMat: { value: new THREE.Matrix4() }, cMat: { value: new THREE.Matrix4() },
  kMapa: { value: null }, cMapa: { value: null }, kCor: { value: new THREE.Color(.98, .90, .78) }, cCor: { value: new THREE.Color(.27, .30, .36) }, aCor2: { value: new THREE.Color(.085, .08, .10) }, texel: { value: 1 / 2048 } };
export const GLSL_LUZ = `
uniform sampler2D kMapa,cMapa; uniform mat4 kMat,cMat; uniform vec3 kDir,cDir,kCor,cCor,aCor2; uniform float texel; varying vec3 vMundo;
float sombra(sampler2D m, mat4 M, vec3 p, float tx){ vec4 q=M*vec4(p,1.); vec3 c=q.xyz/q.w*.5+.5; if(c.x<0.||c.x>1.||c.y<0.||c.y>1.) return 1.; float s=0.;
  vec2 f=fract(c.xy/tx-.5), b=(floor(c.xy/tx-.5)+.5)*tx; float z=c.z-.0004;
  float s00=step(z,texture2D(m,b).r), s10=step(z,texture2D(m,b+vec2(tx,0.)).r), s01=step(z,texture2D(m,b+vec2(0.,tx)).r), s11=step(z,texture2D(m,b+vec2(tx)).r);
  return mix(mix(s00,s10,f.x),mix(s01,s11,f.x),f.y); }
vec3 iluminar(vec3 cor, vec3 n, vec3 ng, vec3 p, float transp){
  float k=dot(n,kDir), c=dot(n,cDir); vec3 o=p+ng*.034;
  float sk=sombra(kMapa,kMat,o+kDir*.01,texel), sc=sombra(cMapa,cMat,o+cDir*.01,texel*2.);
  vec3 l=kCor*max(k,0.)*sk+cCor*max(c,0.)*2.*sc+aCor2*(.75+.35*n.y);
  if(transp>0.) l+=kCor*vec3(1.,.72,.55)*max(-k,0.)*transp*sombra(kMapa,kMat,p+kDir*.05,texel);
  return cor*l; }
`;
const TEXTURA = `
uniform sampler2D uPapel; uniform float uGrao; varying vec3 vRest; varying vec3 vCor;
float papel(vec3 p, float e){ vec3 n=abs(normalize(cross(dFdx(vRest),dFdy(vRest))+1e-9)); n=pow(n,vec3(6.)); n/=n.x+n.y+n.z;
  return texture2D(uPapel,p.xy*e).r*n.z+texture2D(uPapel,p.yz*e).r*n.x+texture2D(uPapel,p.zx*e).r*n.y; }
`;
export const VERT = `void main(){ vec4 m=modelMatrix*vec4(deforma(position),1.); vRest=position; vCor=aCor; vMundo=m.xyz; gl_Position=projectionMatrix*viewMatrix*m; }`;
export function materialPapel(u, tex, { grao = 1, vertice = null } = {}) {
  const uniforms = { ...u, ...LUZ, uPapel: { value: tex }, uGrao: { value: grao } }, vertexShader = "varying vec3 vMundo;\n" + (vertice ?? DEFORMA) + VERT;
  const m = new THREE.ShaderMaterial({ uniforms, vertexShader, side: THREE.DoubleSide, fragmentShader: GLSL_LUZ + TEXTURA + `void main(){
    vec3 sx=dFdx(vMundo), sy=dFdy(vMundo), ng=normalize(cross(sx,sy)); if(dot(ng,cameraPosition-vMundo)<0.) ng=-ng;
    float pf=papel(vRest,.55*uGrao), pg=papel(vRest+3.7,.11*uGrao), h=pf*.030/uGrao;
    vec3 r1=cross(sy,ng), r2=cross(ng,sx); float dt=dot(sx,r1); vec3 g=sign(dt)*(dFdx(h)*r1+dFdy(h)*r2); vec3 n=normalize(abs(dt)*ng-g*.8);
    vec3 cor=vCor*(1.+(pf-.5)*.42+(pg-.5)*.75); gl_FragColor=vec4(iluminar(cor,n,ng,vMundo,.22),1.); }` });
  return { m, p: new THREE.ShaderMaterial({ uniforms: { ...u }, vertexShader, side: THREE.DoubleSide, fragmentShader: "void main(){ gl_FragColor=vec4(1.); }" }) };
}
const cor3 = h => { const c = new THREE.Color(h); return [c.r, c.g, c.b]; };   // hex em sRGB vira linear
export { cor3 };

// Junta milhares de peças numa malha só; cada uma sabe quando solta, para onde vai e como gira.
export class Pecas {
  constructor() { this.a = { position: [], normal: [], aCor: [], aPiv: [], aVel: [], aEixo: [], aDir: [], aDad: [] }; }
  tri(A, B, C, cor, d) {
    const a = this.a, ux = B[0]-A[0], uy = B[1]-A[1], uz = B[2]-A[2], vx = C[0]-A[0], vy = C[1]-A[1], vz = C[2]-A[2];
    let n = [uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx]; const l = Math.hypot(...n) || 1; n = n.map(x => x / l);
    for (const p of [A, B, C]) { a.position.push(...p); a.normal.push(...n); a.aCor.push(...cor); a.aPiv.push(...(d.piv ?? [0,0,0])); a.aVel.push(...(d.vel ?? [0,0,0]));
      a.aEixo.push(...(d.eixo ?? [0,0,1])); a.aDir.push(...(d.dir ?? [0,0,1])); a.aDad.push(...(d.dad ?? [0,0,0,0])); }
  }
  // Folha com espessura, recortada em peças. donos[i] = peça do triângulo i; dados(peça, centro, tamanho) = movimento.
  folha(v, tris, donos, z, esp, cores, dados) {
    const por = new Map(); tris.forEach((t, i) => { if (!por.has(donos[i])) por.set(donos[i], []); por.get(donos[i]).push(t); });
    for (const [dono, ts] of por) {
      let cx = 0, cy = 0, k = 0; const ar = new Map();
      for (const t of ts) for (let i = 0; i < 3; i++) { cx += v[t[i]][0]; cy += v[t[i]][1]; k++; const a = t[i], b = t[(i+1)%3], q = a < b ? a+"_"+b : b+"_"+a; ar.set(q, ar.has(q) ? null : [a, b]); }
      const d = dados(dono, [cx/k, cy/k, z], ts.length), c = d.cores ?? cores;
      for (const t of ts) { const [A,B,C] = t.map(i => v[i]);
        this.tri([A[0],A[1],z+esp/2],[B[0],B[1],z+esp/2],[C[0],C[1],z+esp/2], c.frente, d); this.tri([A[0],A[1],z-esp/2],[C[0],C[1],z-esp/2],[B[0],B[1],z-esp/2], c.verso, d); }
      for (const e of ar.values()) if (e) { const A = v[e[0]], B = v[e[1]]; this.tri([A[0],A[1],z-esp/2],[B[0],B[1],z-esp/2],[B[0],B[1],z+esp/2], c.miolo, d); this.tri([A[0],A[1],z-esp/2],[B[0],B[1],z+esp/2],[A[0],A[1],z+esp/2], c.miolo, d); }
    }
  }
  geometria() { const g = new THREE.BufferGeometry(); for (const [k, v] of Object.entries(this.a)) g.setAttribute(k, new THREE.Float32BufferAttribute(v, k === "aDad" ? 4 : 3));
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e4); this.a = null; return g; }
}
export function malha(geo, mat) { const m = new THREE.Mesh(geo, mat.m); m.userData.prof = mat.p; m.userData.cor = mat.m; m.frustumCulled = false; return m; }

// Pedra dobrada em papel: icosaedro torto, com poucas faces, achatado embaixo.
const F = (1 + Math.sqrt(5)) / 2, IV = [[-1,F,0],[1,F,0],[-1,-F,0],[1,-F,0],[0,-1,F],[0,1,F],[0,-1,-F],[0,1,-F],[F,0,-1],[F,0,1],[-F,0,-1],[-F,0,1]].map(v => v.map(x => x / 1.902));
const IT = [[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]];
export function pedra(P, s, centro, r, cor, d, verso) {
  const e = [.75 + s()*.5, .7 + s()*.5, .6 + s()*.45], g = s() * 6.28, cg = Math.cos(g), sg = Math.sin(g);
  const vs = IV.map(v => { const k = r * (.78 + s()*.44), x = v[0]*e[0]*k, y = v[1]*e[1]*k, z = v[2]*e[2]*k; return [centro[0]+x*cg-y*sg, centro[1]+x*sg+y*cg, centro[2]+z]; });
  for (const t of IT) { const m = .93 + s()*.14; P.tri(vs[t[0]], vs[t[1]], vs[t[2]], (verso && s() < .3 ? verso : cor).map(x => x*m), d); }
}
// Lasca de poeira: um pedacinho de papel dobrado ao meio.
export function floco(P, s, centro, r, cor, d) {
  const g = s()*6.28, c = Math.cos(g)*r, q = Math.sin(g)*r, k = .5 + s()*.8, h = r*(.2+s()*.5), [x,y,z] = centro;
  const A = [x-c,y-q,z], B = [x+c,y+q,z], C = [x-q*k,y+c*k,z+h], D = [x+q*k*.7,y-c*k*.7,z+h*.7];
  P.tri(A,B,C,cor,d); P.tri(B,A,D,cor.map(v => v*.9),d);
}
