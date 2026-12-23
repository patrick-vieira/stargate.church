// Mede o corte-1.mp4 contra planos.json. Saída: medidas.md + trabalho/folha.png
// Uso: node medir.mjs   (precisa de corte-1.mp4, trabalho/sem-letras.mp4 e os stems de montar.mjs)
import {readFileSync, writeFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {resolve} from 'node:path';
import {filme} from './filme.mjs';
const F = filme(process.argv.slice(2));
const J = JSON.parse(readFileSync(F.planos, 'utf8'));
const FONTE = F.fonte(J.letras.fonte);
const TEMPOS = JSON.parse(readFileSync(resolve(F.voz, 'tempos.json'), 'utf8'));
const MP4 = `${F.saidas}/corte-1.mp4`, SL = `${F.saidas}/trabalho/sem-letras.mp4`;
const run = (c, a) => spawnSync('nice', ['-n', '10', c, ...a], {maxBuffer: 1 << 30});
const out = [];
const P = (...x) => { out.push(x.join(' ')); console.log(...x); };

// ---- 1. formato ----
const pr = JSON.parse(run('ffprobe', ['-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries', 'stream=width,height,r_frame_rate,nb_read_frames,duration', '-of', 'json', MP4]).stdout).streams[0];
const dA = parseFloat(run('ffprobe', ['-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=duration', '-of', 'csv=p=0', MP4]).stdout);
P('## 1. Formato'); P(`${pr.width}×${pr.height}, ${pr.r_frame_rate} qps, ${pr.nb_read_frames} quadros, vídeo ${pr.duration} s, áudio ${dA.toFixed(3)} s\n`);

// ---- quadros em cinza ----
const GW = 240, GH = 135;
function gray(file, vf) { const r = run('ffmpeg', ['-nostdin', '-v', 'error', '-i', file, '-fps_mode', 'passthrough', '-vf', `${vf},scale=${GW}:${GH},format=gray`, '-f', 'rawvideo', '-']); const n = r.stdout.length / (GW * GH); return Array.from({length: n}, (_, i) => r.stdout.subarray(i * GW * GH, (i + 1) * GW * GH)); }
const pearson = (a, b) => { let sa = 0, sb = 0; for (let i = 0; i < a.length; i++) { sa += a[i]; sb += b[i]; } sa /= a.length; sb /= b.length; let n = 0, da = 0, db = 0; for (let i = 0; i < a.length; i++) { n += (a[i] - sa) * (b[i] - sb); da += (a[i] - sa) ** 2; db += (b[i] - sb) ** 2; } return n / Math.sqrt(da * db || 1); };
const mad = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += Math.abs(a[i] - b[i]); return s / a.length; };

// ---- 2. cortes ----
P('## 2. Cortes: pedido × obtido (quadros, 30 qps)');
P('| Plano | Pedido (qd) | Pedido (s) | Maior mudança vista em | Casa com o 1º quadro da origem em | Diferença |'); P('|---|---|---|---|---|---|');
for (const [i, p] of J.planos.entries()) {
  const a = Math.max(0, p.ini - 3);
  const fr = gray(MP4, `select='between(n,${a},${p.ini + 3})'`);
  let mudou = '—', casa = '—', dif = '';
  if (i > 0) { let best = -1, bk = 0; for (let k = 1; k < fr.length; k++) { const d = mad(fr[k - 1], fr[k]); if (d > best) { best = d; bk = a + k; } } mudou = bk; }
  if (p.arquivo) {
    const o = gray(resolve(F.videos, p.arquivo), `select='eq(n,${p.trecho[0]})'`)[0];
    let best = -2, bk = 0; fr.forEach((f, k) => { const c = pearson(f, o); if (c > best) { best = c; bk = a + k; } });
    casa = bk; dif = bk - p.ini;
  } else if (i > 0) dif = mudou - p.ini;
  P(`| ${p.plano} | ${p.ini} | ${(p.ini / 30).toFixed(3)} | ${mudou} | ${casa} | ${dif} |`);
}
P(`Fim: ${J.planos.at(-1).fim} quadros = ${(J.planos.at(-1).fim / 30).toFixed(3)} s\n`);

// ---- áudio ----
function pcm(f) { const r = run('ffmpeg', ['-nostdin', '-v', 'error', '-i', f, '-vn', '-f', 'f32le', '-ac', '1', '-ar', '48000', '-']); return new Float32Array(r.stdout.buffer.slice(r.stdout.byteOffset, r.stdout.byteOffset + r.stdout.length)); }
const db = x => 20 * Math.log10(x + 1e-12);
const rms = (a, s, e) => { s = Math.max(0, Math.floor(s * 48000)); e = Math.min(a.length, Math.floor(e * 48000)); let t = 0; for (let i = s; i < e; i++) t += a[i] * a[i]; return db(Math.sqrt(t / Math.max(1, e - s))); };
const pico = (a, s, e) => { let m = 0, k = 0; for (let i = Math.floor(s * 48000); i < Math.min(a.length, e * 48000); i++) if (Math.abs(a[i]) > m) { m = Math.abs(a[i]); k = i; } return [k / 48000, db(m)]; };
const lufs = (f, ss, to) => { const r = run('ffmpeg', ['-nostdin', '-hide_banner', ...(ss != null ? ['-ss', String(ss), '-to', String(to)] : []), '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-']); const m = /I:\s+(-?[\d.]+) LUFS/.exec(r.stderr.toString().split('Summary')[1] || ''); return m ? +m[1] : null; };

P('## 3. O golpe');
const mix = pcm(MP4);
const [tp, dbp] = pico(mix, 23, 25);
const palavras = TEMPOS.cenas.flatMap(c => c.palavras);
const antes = palavras.filter(w => w.fim_global < 24).at(-1);
P(`Pico do som na mixagem final (janela 23–25 s): ${tp.toFixed(4)} s (${dbp.toFixed(1)} dBFS). Quadro de contato: ${(708 / 30).toFixed(2)} s = quadro 708. Pico cai no quadro ${Math.round(tp * 30)}.`);
P(`Última palavra antes do golpe: «${antes.palavra}», termina em ${antes.fim_global} s. Primeira palavra depois: «${palavras.find(w => w.inicio_global > 24).palavra}» em ${palavras.find(w => w.inicio_global > 24).inicio_global} s.\n`);

P('## 4. Volumes');
const voz = `${F.saidas}/trabalho/stem-voz.wav`, fundo = `${F.saidas}/trabalho/stem-fundo.wav`;
P(`Voz inteira (stem): ${lufs(voz)} LUFS integrado (alvo −18).`);
P(`Golpe 23,60–24,50 na mixagem: ${lufs(MP4, 23.6, 24.5)} LUFS · pico ${dbp.toFixed(1)} dBFS (batida a 0 dB).`);
P(`Motor da sonda 47,33–50,03 (só o fundo): ${lufs(fundo, 47.33, 50.03)} LUFS (sonda a −7 dB).`);
P(`Cratera 50,03–56,83 (só o fundo): ${lufs(fundo, 50.03, 56.83)} LUFS (a −3 dB).\n`);

P('## 5. Voz coberta? (RMS nos instantes das palavras; voz menos fundo, em dB)');
P('| Cena | Voz (dB RMS) | Fundo (dB RMS) | Voz − fundo | Observação |'); P('|---|---|---|---|---|');
const av = pcm(voz), af = pcm(fundo);
for (const c of TEMPOS.cenas) {
  let sv = 0, sf = 0, n = 0, ft = 0;
  for (const w of c.palavras) { const s = Math.floor(w.inicio_global * 48000), e = Math.floor(w.fim_global * 48000); for (let i = s; i < e; i++) { sv += av[i] ** 2; if (i < af.length) sf += af[i] ** 2; n++; } }
  const rv = db(Math.sqrt(sv / n)), rf = db(Math.sqrt(sf / n));
  P(`| ${c.cena} | ${rv.toFixed(1)} | ${rf < -90 ? '(sem fundo)' : rf.toFixed(1)} | ${rf < -90 ? '—' : (rv - rf).toFixed(1)} | ${rf < -90 ? 'cartões: só voz' : rv - rf < 6 ? 'ATENÇÃO: fundo perto da voz' : 'voz por cima'} |`);
}
P('');

// ---- 6. cor da pedra ----
P('## 6. Cor média da pedra (antes → depois). Pedra = pixels com luma > 55 e sem dominante de azul do céu; média por canal de 0 a 255.');
function pedra(file, vf) {
  const r = run('ffmpeg', ['-nostdin', '-v', 'error', '-i', file, '-fps_mode', 'passthrough', '-vf', `${vf},scale=480:270,format=rgb24`, '-f', 'rawvideo', '-']).stdout; const fs = 480 * 270 * 3;
  let n = 0, R = 0, G = 0, B = 0, Y = 0, clip = 0, tot = 0;
  for (let f = 0; f < r.length / fs; f++) for (let i = f * fs; i < (f + 1) * fs; i += 3) {
    const y = 0.2126 * r[i] + 0.7152 * r[i + 1] + 0.0722 * r[i + 2]; tot++;
    if (y > 55 && r[i + 2] - r[i] < 14) { n++; R += r[i]; G += r[i + 1]; B += r[i + 2]; Y += y; if (y > 245) clip++; }
  }
  return {R: R / n, G: G / n, B: B / n, Y: Y / n, clip: clip / n * 100, rochaPct: n / tot * 100};
}
P('| Cena | Antes: luma · R G B | Depois: luma · R G B | Claros ≥245 antes → depois | Pedra no quadro |'); P('|---|---|---|---|---|');
const grupos = {'Batida (3B+3C)': ['3B', '3C'], 'Sonda (5B+5C)': ['5B', '5C'], 'Cratera (6A+6B)': ['6A', '6B'], 'Cratera 6A (voo, com máscara)': ['6A'], 'Cratera 6B (face)': ['6B']};
for (const [nome, ids] of Object.entries(grupos)) {
  const ps = ids.map(i => J.planos.find(p => p.plano === i));
  const a = ps.map(p => pedra(resolve(F.videos, p.arquivo), `trim=start_frame=${p.trecho[0]}:end_frame=${p.trecho[1]},select='not(mod(n,3))'`));
  const d = ps.map(p => pedra(SL, `trim=start_frame=${p.ini}:end_frame=${p.fim},select='not(mod(n,3))'`));
  const m = (x, k) => x.reduce((s, v) => s + v[k], 0) / x.length, f = v => `${v.Y.toFixed(1)} · ${v.R.toFixed(0)} ${v.G.toFixed(0)} ${v.B.toFixed(0)}`;
  const A = {Y: m(a, 'Y'), R: m(a, 'R'), G: m(a, 'G'), B: m(a, 'B')}, D = {Y: m(d, 'Y'), R: m(d, 'R'), G: m(d, 'G'), B: m(d, 'B')};
  P(`| ${nome} | ${f(A)} | ${f(D)} | ${m(a, 'clip').toFixed(2)} % → ${m(d, 'clip').toFixed(2)} % | ${m(d, 'rochaPct').toFixed(0)} % |`);
}
P('');

// ---- 7. folha de 20 quadros ----
const fdir = `${F.saidas}/trabalho/folha`; spawnSync('mkdir', ['-p', fdir]);
J.planos.forEach((p, i) => {
  const l = p.letras[0]; const t = l ? (Math.round(l.entrada * 30) + Math.round(l.saida * 30)) / 2 / 30 : (p.ini + p.fim) / 60;
  run('ffmpeg', ['-nostdin', '-v', 'error', '-y', '-ss', t.toFixed(3), '-i', MP4, '-frames:v', '1', '-vf',
    `scale=480:270,drawbox=x=0:y=${Math.round(J.letras.base_acima_da_legenda_px / 4)}:w=480:h=1:color=red@0.8:t=fill,drawtext=fontfile=${FONTE}:text='${p.plano}':fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6:x=4:y=4`, `${fdir}/q${String(i).padStart(2, '0')}.png`]);
});
run('ffmpeg', ['-nostdin', '-v', 'error', '-y', '-framerate', '1', '-i', `${fdir}/q%02d.png`, '-vf', 'tile=5x4:padding=4:color=0x101010', '-frames:v', '1', `${F.saidas}/trabalho/folha.png`]);
P('Folha: trabalho/folha.png (linha vermelha = topo da faixa da legenda, y = base_acima_da_legenda_px)');
writeFileSync(`${F.saidas}/medidas.md`, out.join('\n') + '\n');
