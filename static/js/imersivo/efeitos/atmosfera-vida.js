import { registar } from "../motor.js";

// A cena e o filtro são HTML/CSS estáticos, inclusive sem JS.
// Registrar no motor mantém o diagnóstico comum, sem loop nem biblioteca.
registar("atmosfera:vida", ({ reduzido }) => {
  if (reduzido) return;
});
