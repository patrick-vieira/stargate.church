// Prova opcional offline: PUPPETEER_CORE e CHROME indicam ferramentas já instaladas.
// Execute após gerar _provas/STAR-117/hub.html com scripts/provar_guia_html.py.
const fs=require('fs'), path=require('path'), assert=require('assert');
const puppeteer=require(process.env.PUPPETEER_CORE || 'puppeteer-core');
const root=process.cwd();
const mime={'.css':'text/css','.js':'text/javascript','.wasm':'application/wasm','.woff2':'font/woff2','.riv':'application/octet-stream','.svg':'image/svg+xml','.webp':'image/webp','.png':'image/png','.jpg':'image/jpeg'};
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
(async()=>{
 const browser=await puppeteer.launch({executablePath:process.env.CHROME || '/usr/bin/google-chrome',headless:true,pipe:true,args:['--no-sandbox','--disable-gpu','--disable-background-networking','--disable-sync','--no-first-run']});
 try {
  for(const width of [390,1440,1920]) for(const mode of ['normal','reduzido','sem-js','falha']) {
   const page=await browser.newPage(); if(mode==='sem-js') await page.setJavaScriptEnabled(false); const requests=[]; const warnings=[];
   await page.setViewport({width,height:900,deviceScaleFactor:1});
   if(mode==='reduzido') await page.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'reduce'}]);
   await page.setRequestInterception(true);
   page.on('console',m=>{if(m.type()==='warn'||m.type()==='error')warnings.push(m.text())});
   page.on('pageerror',e=>warnings.push(e.message));
   page.on('request',async req=>{
    const u=new URL(req.url()); requests.push(u.pathname);
    if(u.origin!=='https://prova.invalid'||!u.pathname.startsWith('/static/')) return req.abort();
    if(mode==='falha'&&u.pathname.endsWith('/rive-canvas-2.35.0.js')) return req.abort();
    const f=path.resolve(root,'static',decodeURIComponent(u.pathname.slice(8)));
    if(!f.startsWith(path.join(root,'static')+path.sep)||!fs.existsSync(f)||!fs.statSync(f).isFile())return req.abort();
    let body=fs.readFileSync(f);
    if(u.pathname.endsWith('/rive-canvas-2.35.0.js')) {
     body=Buffer.concat([body,Buffer.from(`\n;{const original=window.rive; const wrapped=Object.create(original); const C=original.Rive; Object.defineProperty(wrapped,'Rive',{value:new Proxy(C,{construct(target,args){const o=args[0], on=o.onLoad; o.onLoad=function(){on();window.__provaRive=instance;};const instance=Reflect.construct(target,args);return instance;}})});window.rive=wrapped;}\n`)]);
    }
    return req.respond({status:200,headers:{'access-control-allow-origin':'*'},contentType:mime[path.extname(f)]||'application/octet-stream',body});
   });
   let html=fs.readFileSync('_provas/STAR-117/hub.html','utf8').replace('<head>','<head><base href="https://prova.invalid/">');
   await page.setContent(html,{waitUntil:'load',timeout:20000}); await page.evaluate(()=>document.fonts.ready); await sleep(1500);
   const before=requests.filter(x=>/rive-canvas|rive-2\.35|narrador\.riv/.test(x)); assert.equal(before.length,0);
   if(mode==='normal') { await page.evaluate(()=>window.dispatchEvent(new Event('scroll'))); } else { await page.focus('.percurso__mapa summary'); await page.keyboard.press('Enter'); }
   if(mode==='normal') {
    try { await page.waitForFunction(()=>document.querySelector('[data-guia-rive]')?.hasAttribute('data-vivo'),{timeout:8000}); } catch(e) { console.log('diagnóstico',JSON.stringify({requests,warnings,estado:await page.evaluate(()=>({guia:!!document.querySelector('[data-guia-rive]'),pausa:document.querySelector('#hb-pausa')?.getAttribute('aria-pressed'),ready:document.readyState}))})); throw e; }
    const diferencas=await page.evaluate(async()=>{
      const r=window.__provaRive, canvas=document.querySelector('[data-guia-rive] canvas');
      const summary=document.querySelector('.percurso__mapa summary'), link=document.querySelector('.percurso__mapa a');
      r.stopRendering();
      // flush() do renderer é vazio: o RAF interno executa a fila após o callback.
      // Tempo idêntico exclui respiração; o RAF seguinte já observa o raster pronto.
      const snap=async()=>{
        await new Promise(resolve=>r.runtime.requestAnimationFrame(()=>{r.lastRenderTime=1000;r._needsRedraw=true;r.draw(1000);r.stopRendering();resolve()}));
        await new Promise(requestAnimationFrame);
        return Array.from(canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data);
      };
      const base=await snap(), repouso=await snap(); const corRepouso=r.viewModelInstance.color('cor').value; const frames={repouso:canvas.toDataURL()};
      summary.dispatchEvent(new FocusEvent('focusin',{bubbles:true})); const foco=await snap(); frames.foco=canvas.toDataURL();
      link.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true})); const ativacao=await snap(); frames.ativacao=canvas.toDataURL();
      r.viewModelInstance.number('humor').value=0; const soHumor=await snap();
      r.viewModelInstance.color('cor').value=corRepouso; const soCor=await snap();
      link.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true})); await snap();
      const dif=(a,b)=>a.reduce((n,v,i)=>n+(v!==b[i]),0);
      r.startRendering(); return {frames,soHumor:dif(ativacao,soHumor),soCor:dif(soHumor,soCor),controle:dif(base,repouso),repousoFoco:dif(repouso,foco),focoAtivacao:dif(foco,ativacao)};
    });
    for(const [estado,url] of Object.entries(diferencas.frames)) fs.writeFileSync(`_provas/STAR-117/canvas-${width}-${estado}.png`,Buffer.from(url.split(',')[1],'base64')); delete diferencas.frames;
    console.log('pixels-controlados',width,JSON.stringify(diferencas));
    assert(diferencas.soHumor>0); assert(diferencas.soCor>0);
    assert.equal(diferencas.controle,0); assert(diferencas.repousoFoco>0); assert(diferencas.focoAtivacao>0);
    await page.focus('.percurso__mapa summary'); await page.keyboard.press('Enter');
    const get=()=>page.evaluate(()=>({humor:window.__provaRive.viewModelInstance.number('humor').value,cor:window.__provaRive.viewModelInstance.color('cor').value,playing:window.__provaRive.isPlaying,canvas:document.querySelectorAll('canvas[data-riv-src]').length}));
    const focus=await get(); assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false); assert.equal(focus.humor,1); assert.equal(focus.canvas,1);
    await page.evaluate(()=>document.querySelector('.percurso__mapa a').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true})));
    const activation=await get(); assert.equal(activation.humor,2);
    await page.evaluate(()=>document.querySelector('#hb-pausa').click()); await sleep(100); const paused=await get(); assert.equal(paused.playing,false);
    await page.evaluate(()=>document.querySelector('#hb-pausa').click()); await sleep(100); const resumed=await get();
    await page.evaluate(()=>dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}))); await sleep(100); const cachePaused=await get(); assert.equal(cachePaused.playing,false);
    await page.evaluate(()=>dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}))); await sleep(100); const cacheResumed=await get(); assert.equal(cacheResumed.playing,true);
    await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));}); await sleep(100); const abaOculta=await get(); assert.equal(abaOculta.playing,false);
    await page.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));}); await sleep(100); const abaVisivel=await get(); assert.equal(abaVisivel.playing,true);
    await page.evaluate(()=>{document.querySelector('[data-guia-rive]').style.visibility='hidden';document.querySelector('[data-guia-rive]').style.display='none';}); await sleep(200); const fora=await get(); assert.equal(fora.playing,false);
    await page.evaluate(()=>{document.querySelector('[data-guia-rive]').style.visibility='';document.querySelector('[data-guia-rive]').style.display='';}); await sleep(200); const voltou=await get(); assert.equal(voltou.playing,true);
    await page.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'reduce'}]); await sleep(100); const reduziu=await get(); assert.equal(reduziu.playing,false);
    assert.equal(await page.evaluate(()=>getComputedStyle(document.querySelector('[data-guia-rive] svg')).opacity),'1');
    await page.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'no-preference'}]); await sleep(100); assert.equal((await get()).playing,true);
    await page.screenshot({path:`_provas/STAR-117/hub-${width}-rive.png`});
    console.log(mode,width,JSON.stringify({before,focus,activation,diferencas,paused,resumed,cachePaused,cacheResumed,abaOculta,abaVisivel,fora,voltou,requests:requests.filter(x=>/rive-canvas|rive-2\.35|narrador\.riv/.test(x)),reduziu,warnings}));
    await page.evaluate(()=>dispatchEvent(new PageTransitionEvent('pagehide',{persisted:false})));
    assert.equal(await page.evaluate(()=>window.__provaRive.destroyed),true);
    assert.equal(await page.evaluate(()=>document.querySelector('[data-guia-rive]').hasAttribute('data-vivo')),false);
   } else {
    await sleep(1500);
    const x=await page.evaluate(()=>({vivo:document.querySelector('[data-guia-rive]').hasAttribute('data-vivo'),svg:getComputedStyle(document.querySelector('[data-guia-rive] svg')).opacity,links:document.querySelectorAll('.percurso__mapa a').length}));
    assert.equal(x.vivo,false); assert.equal(x.svg,'1'); assert(x.links>0);
    const loads=requests.filter(x=>/rive-canvas|rive-2\.35|narrador\.riv/.test(x));
    if(mode==='reduzido'||mode==='sem-js')assert.equal(loads.length,0); else assert(loads.some(x=>x.includes('rive-canvas')));
    console.log(mode,width,JSON.stringify({before,state:x,requests:loads,warnings}));
   }
   await page.close();
  }
 } finally {await browser.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1});
