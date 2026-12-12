// A preferência só é usada quando válida; movimento reduzido prevalece.
export function modoInicial(reduzido, guardado) {
  if (reduzido) return 'sobrio';
  return guardado === 'sobrio' || guardado === 'ludico' ? guardado : 'ludico';
}
