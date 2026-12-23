// Matemática da cena: sorteio por semente, curvas de tempo e trilhas de câmera. Tudo é função pura.
export function sorteio(semente) {
  let a = semente >>> 0;
  return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
export const lim = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a, b, k) => a + (b - a) * k;
export const suave = (a, b, x) => { const k = lim((x - a) / (b - a)); return k * k * (3 - 2 * k); };
export const sai = (k, n = 3) => 1 - Math.pow(1 - lim(k), n);
export const entra = (k, n = 3) => Math.pow(lim(k), n);
// Mola amortecida que parte de 1 e assenta em 0.
export const mola = (s, freq, amort) => s <= 0 ? 0 : Math.exp(-amort * s) * Math.sin(freq * s);
// Trilha: chaves [t, v1, v2, ...], curva cúbica que não passa do ponto (monotônica por canal).
export function trilha(ch) {
  const n = ch.length, m = ch[0].length, d = ch.map(() => Array(m).fill(0));
  for (let c = 1; c < m; c++) for (let i = 1; i < n - 1; i++) {
    const h0 = ch[i][0] - ch[i-1][0], h1 = ch[i+1][0] - ch[i][0];
    const s0 = (ch[i][c] - ch[i-1][c]) / h0, s1 = (ch[i+1][c] - ch[i][c]) / h1;
    d[i][c] = s0 * s1 <= 0 ? 0 : 3 * (h0 + h1) / ((2 * h1 + h0) / s0 + (h1 + 2 * h0) / s1);
  }
  return t => {
    if (t <= ch[0][0]) return ch[0].slice(1);
    if (t >= ch[n-1][0]) return ch[n-1].slice(1);
    let i = 0; while (t > ch[i+1][0]) i++;
    const h = ch[i+1][0] - ch[i][0], k = (t - ch[i][0]) / h, k2 = k*k, k3 = k2*k, r = [];
    for (let c = 1; c < m; c++) r.push((2*k3-3*k2+1)*ch[i][c] + (k3-2*k2+k)*h*d[i][c] + (-2*k3+3*k2)*ch[i+1][c] + (k3-k2)*h*d[i+1][c]);
    return r;
  };
}
