// Monta o corte de trabalho de um filme a partir do projeto dele (veja projeto/).
// Uso: node montar.mjs [--filme=hera] [saida.mp4]   (filme inteiro)
//      node montar.mjs --so=6A [saida.mp4]          (só um plano, sem som, para teste)
//      node montar.mjs --so-comandos                (mostra os comandos do ffmpeg, sem rodar)
//      --projeto=arquivo.json usa outro projeto; --final exige origem e licença de todo ativo.
// Rodar de novo dá o mesmo vídeo: nada aqui depende de hora, sorteio ou estado.
import {writeFileSync, mkdirSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {resolve} from 'node:path';
import {filme} from './filme.mjs';
import {somador} from '../projeto/arquivos.mjs';
import {ler} from '../projeto/revisoes.mjs';
import {validar} from '../projeto/validar.mjs';

const args = process.argv.slice(2);
const so = (args.find(a => a.startsWith('--so=')) || '').slice(5) || null;
const F = filme(args);
const saida = resolve(args.find(a => !a.startsWith('--')) || `${F.saidas}/${so ? `parcial-${so}` : 'corte-1'}.mp4`);
const J = ler(F.pasta, args.find(a => a.startsWith('--projeto='))?.slice(10));
const soComandos = args.includes('--so-comandos');
if (!soComandos) {
  const erros = validar(J, somador(F.nome), {final: args.includes('--final')});
  if (erros.length) { console.error(`${erros.join('\n')}\n${erros.length} erro(s): nada foi montado.`); process.exit(1); }
}
const TRAB = `${F.saidas}/trabalho`;
mkdirSync(`${TRAB}/txt`, {recursive: true});
const {fps: FPS} = J;
const {largura: W, altura: H} = J.formatos[0];
const LETRAS = J.marca.letras;
const quadros = s => Math.round(s * FPS);
const ativo = id => J.ativos.find(a => a.id === id);
const SR = 48000;
const rel = id => resolve(F.videos, ativo(id).arquivo);
const seg = q => (q / FPS).toFixed(6);
const seg6 = s => Math.round(s * 1e6) / 1e6;
// As cenas em quadros do filme, que é a unidade do ffmpeg.
const planos = J.cenas.map(c => ({...c, ini: quadros(c.inicio), fim: quadros(c.inicio) + quadros(c.duracao)}));
const pl = so ? planos.filter(p => p.id === so) : planos;
if (!pl.length) throw new Error(`plano ${so} não existe`);
const T0 = so ? pl[0].ini : 0;           // deslocamento do relógio no modo --so
const TOTAL = (so ? pl[0].fim - pl[0].ini : planos.at(-1).fim);
const hex = c => '0x' + c.replace('#', '');
const nice = (cmd, a, opt = {}) => spawnSync('nice', ['-n', '10', cmd, ...a], {encoding: 'utf8', maxBuffer: 1 << 28, ...opt});
const mostrar = (cmd, a) => console.log(JSON.stringify([cmd, ...a]));

// ---------- cor da cratera: clarear em pontos de exposição, joelho nos claros, claros mais quentes ----------
function gradeCratera(c) {
  const g = Math.pow(2, c.ponto), t = c.joelho;
  const L = `pow(val/maxval,2.2)*${g.toFixed(5)}`;
  const u = `((${L})-${t})/${(1 - t).toFixed(4)}`;
  const e = `'maxval*pow(if(gt(${L},${t}),${t}+${(1 - t).toFixed(4)}*(${u})/(1+(${u})),${L}),1/2.2)'`;
  return `format=gbrp,lutrgb=r=${e}:g=${e}:b=${e},colorbalance=rh=${c.aquecer.r}:gh=0.01:bh=${c.aquecer.b}`;
}

// ---------- vídeo ----------
const fil = [];
const ent = [];            // entradas -i
const rots = [];
const fonte = F.fonte(LETRAS.fonte);
function cartaoTxt(nome, texto) { const f = `${TRAB}/txt/${nome}.txt`; writeFileSync(f, texto); return f; }
function quebra(s, n = 44) { const o = []; let l = ''; for (const w of s.split(' ')) { if ((l + ' ' + w).trim().length > n) { o.push(l); l = w; } else l = (l + ' ' + w).trim(); } o.push(l); return o.join('\n'); }
pl.forEach((p, i) => {
  const n = p.fim - p.ini, r = `p${i}`; rots.push(`[${r}]`);
  if (p.motor === 'cartao') {
    const cz = p.conteudo;
    const idf = cartaoTxt(`id-${p.id}`, `Plano ${p.id}`);
    const frf = cartaoTxt(`frase-${p.id}`, quebra(cz.frase));
    const avf = cartaoTxt(`aviso-${p.id}`, `CARTÃO · falta filmar (${cz.ficha})`);
    const dt = (f, tam, cor, y) => `drawtext=fontfile=${fonte}:textfile=${f}:fontsize=${tam}:fontcolor=${cor}:x=(w-text_w)/2:y=${y}:line_spacing=14`;
    fil.push(`color=c=${hex(cz.azul)}:s=${W}x${H}:r=${FPS},trim=end_frame=${n},setpts=PTS-STARTPTS,` +
      `${dt(avf, 34, '0x7f93b4', 90)},${dt(idf, 190, '0xaebbd4', 160)},${dt(frf, 44, '0x9fb0cc', 420)},setsar=1,format=yuv420p[${r}]`);
  } else {
    const k = ent.length; ent.push(rel(p.conteudo.ativo));
    const [a, b] = p.conteudo.trecho.map(quadros);
    if (b - a !== n) throw new Error(`${p.id}: trecho de ${b - a} quadros, plano de ${n}`);
    let cad = `[${k}:v]trim=start_frame=${a}:end_frame=${b},setpts=PTS-STARTPTS,fps=${FPS},scale=${W}:${H},setsar=1`;
    if (p.conteudo.cor) {
      const c = p.conteudo.cor;
      fil.push(`${cad},${gradeCratera(c)},split[g${i}a][g${i}b]`);
      const m = c.mascara_rocha_lisa, f = 0.15, F = 150;
      fil.push(`color=c=black:s=480x270:r=${FPS},format=gray,trim=end_frame=${n},setpts=PTS-STARTPTS,` +
        `geq=lum='255*clip(min((T-${(m.de_s - f).toFixed(3)})/${f},(${(m.ate_s + f).toFixed(3)}-T)/${f}),0,1)*clip((X*4-${m.x[0]})/${F},0,1)*clip((Y*4-${m.y[0]})/${F},0,1)',` +
        `scale=${W}:${H}:flags=bicubic,format=gbrp[m${i}]`);
      fil.push(`[g${i}b]lutrgb=r=val*${m.escurece}:g=val*${m.escurece}:b=val*${m.escurece}[e${i}]`);
      fil.push(`[g${i}a][e${i}][m${i}]maskedmerge,format=yuv420p[${r}]`);
    } else fil.push(`${cad},format=yuv420p[${r}]`);
  }
});
fil.push(`${rots.join('')}concat=n=${pl.length}:v=1:a=0[cv]`);

// ---------- letras (todas, no relógio do filme; podem passar do fim do plano) ----------
let cad = '[cv]'; let nl = 0;
for (const p of pl) for (const l of (args.includes('--sem-letras') ? [] : p.textos)) {
  // O tempo do texto é relativo à cena; aqui volta ao relógio do filme.
  const noFilme = t => Math.round(seg6(p.inicio + t) * FPS) / FPS - T0 / FPS;
  const a = noFilme(l.entrada), b = noFilme(l.saida), f = LETRAS.fade_s;
  const tf = cartaoTxt(`letra-${p.id}-${nl}`, l.texto);
  const yy = l.ancora === 'canto' ? '56' : `${l.ancora === 'acima' ? LETRAS.base_acima_da_legenda_px - 160 : LETRAS.base_acima_da_legenda_px}-text_h`;
  const xx = l.ancora === 'canto' ? '64' : '(w-text_w)/2';
  fil.push(`${cad}drawtext=fontfile=${fonte}:textfile=${tf}:fontsize=${LETRAS.tamanho}:fontcolor=${hex(LETRAS.cor)}:` +
    `borderw=2:bordercolor=0x000000@0.55:shadowcolor=0x000000@0.75:shadowx=4:shadowy=4:line_spacing=12:x=${xx}:y=${yy}:` +
    `enable='between(t,${a.toFixed(4)},${b.toFixed(4)})':alpha='clip(min((t-${a.toFixed(4)})/${f},(${b.toFixed(4)}-t)/${f}),0,1)'[l${nl}]`);
  cad = `[l${nl}]`; nl++;
}
fil.push(`${cad}null[vf]`);

// ---------- som ----------
const maps = ['-map', '[vf]']; let audioArgs = ['-an'];
const extra = [];
if (!so) {
  const voz = J.cenas.flatMap(c => c.falas).map(f => resolve(F.voz, ativo(f.ativo).arquivo));
  // 1ª passada: mede a voz inteira e acha o ganho estático para -18 LUFS
  const medir = ['-nostdin', '-hide_banner', ...voz.flatMap(v => ['-i', v]),
    '-filter_complex', voz.map((_, i) => `[${i}:a]`).join('') + `concat=n=${voz.length}:v=0:a=1,ebur128=framelog=quiet`, '-f', 'null', '-'];
  let I = J.marca.voz_lufs;
  if (soComandos) mostrar('ffmpeg', medir);       // sem medir, o ganho sai como zero
  else {
    const m = nice('ffmpeg', medir);
    I = parseFloat(/I:\s+(-?[\d.]+) LUFS/g.exec(m.stderr.split('Summary')[1])[1]);
  }
  const ganhoVoz = J.marca.voz_lufs - I;
  if (!soComandos) console.log(`voz: ${I} LUFS medidos, ganho ${ganhoVoz.toFixed(3)} dB`);
  const base = ent.length;
  voz.forEach(v => ent.push(v));
  fil.push(voz.map((_, i) => `[${base + i}:a]aformat=sample_rates=${SR}:channel_layouts=mono`).map((s, i) => s + `[v${i}]`).join(';'));
  fil.push(voz.map((_, i) => `[v${i}]`).join('') + `concat=n=${voz.length}:v=0:a=1,volume=${ganhoVoz.toFixed(4)}dB,atrim=0:${TOTAL / FPS},asetpts=PTS-STARTPTS,asplit[vz1][vz2]`);
  // fundo: o som de cada trecho de vídeo, com o ganho do plano, no quadro do plano
  const ks = []; let k = 0;
  pl.forEach((p, i) => {
    if (p.motor === 'cartao') return;
    const idx = [...pl.keys()].filter(j => pl[j].motor !== 'cartao').indexOf(i);   // posição na lista de entradas de vídeo
    const d = Math.round(p.ini / FPS * SR);
    fil.push(`[${idx}:a]atrim=start=${seg(quadros(p.conteudo.trecho[0]))}:end=${seg(quadros(p.conteudo.trecho[1]))},asetpts=PTS-STARTPTS,aformat=sample_rates=${SR}:channel_layouts=mono,volume=${p.som.ganho_db}dB,adelay=${d}S[f${k}]`);
    ks.push(`[f${k++}]`);
  });
  fil.push(`${ks.join('')}amix=inputs=${ks.length}:normalize=0:duration=longest,atrim=0:${TOTAL / FPS},asetpts=PTS-STARTPTS,asplit[fd1][fd2]`);
  fil.push(`[vz1][fd1]amix=inputs=2:normalize=0:duration=longest,atrim=0:${TOTAL / FPS},alimiter=limit=0.71:attack=3:release=60:level=0,pan=stereo|c0=c0|c1=c0[af]`);
  maps.push('-map', '[af]'); audioArgs = ['-c:a', 'aac', '-b:a', '256k'];
  extra.push('-map', '[vz2]', '-c:a', 'pcm_s16le', `${TRAB}/stem-voz.wav`, '-map', '[fd2]', '-c:a', 'pcm_s16le', `${TRAB}/stem-fundo.wav`);
}

const scriptF = `${TRAB}/filtro.txt`; writeFileSync(scriptF, fil.join(';\n'));
const cmd = ['-nostdin', '-hide_banner', '-y', '-threads', '3', '-filter_complex_threads', '1', ...ent.flatMap(e => ['-i', e]),
  '-filter_complex_script', scriptF, ...maps, '-frames:v', String(TOTAL), '-r', String(FPS), '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p',
  ...audioArgs, '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:v', '+bitexact', '-flags:a', '+bitexact', '-movflags', '+faststart', saida, ...extra];
if (soComandos) { mostrar('ffmpeg', cmd); console.log(fil.join(';\n')); process.exit(0); }
const r = nice('ffmpeg', cmd, {stdio: ['ignore', 'inherit', 'pipe']});
if (r.status !== 0) { console.error(r.stderr.split('\n').slice(-25).join('\n')); process.exit(1); }
console.log('pronto:', saida);
