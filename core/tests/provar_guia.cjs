const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const fonte = fs.readFileSync(process.argv[2], 'utf8');
const tick = () => new Promise(resolve => setImmediate(resolve));

function ambiente(reduzidoInicial = false, cargaManual = false) {
  class Alvo {
    constructor() { this.listeners = new Map(); }
    addEventListener(tipo, fn) { if (!this.listeners.has(tipo)) this.listeners.set(tipo, new Set()); this.listeners.get(tipo).add(fn); }
    removeEventListener(tipo, fn) { this.listeners.get(tipo)?.delete(fn); }
    emitir(tipo, evento = {}) { for (const fn of this.listeners.get(tipo) || []) fn(evento); }
  }
  const janela = new Alvo(), doc = new Alvo(), nav = new Alvo(), media = new Alvo();
  const canvas = {dataset:{rivJs:'/runtime.js',rivWasm:'/runtime.wasm',rivSrc:'/narrador.riv'}};
  const el = {dataset:{}, querySelector:()=>canvas, closest:()=>nav};
  const pausa = {value:'false', getAttribute:()=>pausa.value};
  nav.contains = target => target === nav || target === link;
  const link = {closest:()=>link};
  Object.assign(doc, {readyState:'complete', hidden:false, activeElement:null, querySelector:s=>s==='[data-guia-rive]'?el:pausa});
  media.matches = reduzidoInicial;
  let io, mutation, criados = 0;
  class IO {constructor(fn){this.fn=fn;io=this} observe(){} disconnect(){this.desligado=true}}
  class MO {constructor(fn){this.fn=fn;mutation=this} observe(){} disconnect(){this.desligado=true}}
  const valores = Object.fromEntries(['humor','era','progresso','cor'].map(k=>[k,{value:null}]));
  class Rive {
    constructor(opcoes) { criados++; this.opcoes=opcoes; this.playing=false; this.viewModelInstance={number:k=>valores[k],color:k=>valores[k]}; if (!cargaManual) queueMicrotask(()=>opcoes.onLoad()); }
    resizeDrawingSurfaceToCanvas(){} play(){this.playing=true} pause(){this.playing=false} cleanup(){this.limpa=true;this.playing=false}
  }
  let instancia;
  janela.rive={RuntimeLoader:{setWasmUrl(){}},Rive:class extends Rive {constructor(o){super(o);instancia=this}}};
  janela.document=doc;
  const contexto={window:janela,document:doc,matchMedia:()=>media,IntersectionObserver:IO,MutationObserver:MO,console,queueMicrotask,getComputedStyle:()=>({color:'rgb(179, 50, 26)'})};
  vm.runInNewContext(fonte,contexto);
  return {janela,doc,nav,media,el,link,pausa,valores,get io(){return io},get mutation(){return mutation},get criados(){return criados},get instancia(){return instancia}};
}

(async()=>{
  const a=ambiente();
  a.io.fn([{isIntersecting:true}]); await tick(); assert.equal(a.criados,0);
  a.nav.emitir('focusin',{target:a.link}); a.janela.emitir('keydown'); await tick(); await tick();
  assert.equal(a.criados,1); assert.equal(a.valores.humor.value,1); assert.equal(a.instancia.playing,true);
  a.nav.emitir('pointerdown',{target:a.link}); assert.equal(a.valores.humor.value,2);
  a.doc.activeElement=a.link; a.nav.emitir('pointerout',{relatedTarget:null}); assert.equal(a.valores.humor.value,2);
  a.doc.activeElement=null; a.nav.emitir('focusout',{relatedTarget:null}); assert.equal(a.valores.humor.value,0);
  a.media.matches=true; a.media.emitir('change'); assert.equal(a.instancia.playing,false);
  a.media.matches=false; a.media.emitir('change'); assert.equal(a.instancia.playing,true); assert.equal(a.criados,1);
  a.io.fn([{isIntersecting:false}]); assert.equal(a.instancia.playing,false);
  a.io.fn([{isIntersecting:true}]); assert.equal(a.instancia.playing,true);
  a.doc.hidden=true; a.doc.emitir('visibilitychange'); assert.equal(a.instancia.playing,false);
  a.doc.hidden=false; a.pausa.value='true'; a.mutation.fn(); assert.equal(a.instancia.playing,false);
  a.pausa.value='false'; a.mutation.fn(); assert.equal(a.instancia.playing,true);
  a.janela.emitir('pagehide',{persisted:true}); assert.equal(a.instancia.playing,false); assert.notEqual(a.instancia.limpa,true);
  a.janela.emitir('pageshow',{persisted:true}); assert.equal(a.instancia.playing,true);
  a.janela.emitir('pagehide',{persisted:false}); assert.equal(a.instancia.limpa,true); assert(a.io.desligado); assert(a.mutation.desligado); assert.equal('vivo' in a.el.dataset,false);
  const b=ambiente(true); b.io.fn([{isIntersecting:true}]); b.janela.emitir('keydown'); await tick(); assert.equal(b.criados,0);
  b.media.matches=false; b.media.emitir('change'); await tick(); await tick(); assert.equal(b.criados,1);
  const c=ambiente(false,true); c.io.fn([{isIntersecting:true}]); c.janela.emitir('keydown'); await tick();
  c.janela.emitir('scroll'); c.io.fn([{isIntersecting:true}]); await tick(); assert.equal(c.criados,1);
  c.janela.emitir('pagehide',{persisted:false}); c.instancia.opcoes.onLoad(); await tick();
  assert.equal(c.instancia.limpa,true); assert.equal('vivo' in c.el.dataset,false);
  c.janela.emitir('pageshow',{persisted:true}); assert.equal(c.criados,1);
  console.log('guia: estados, visibilidade, pausa, limpeza e redução OK');
})().catch(erro=>{console.error(erro);process.exitCode=1});
