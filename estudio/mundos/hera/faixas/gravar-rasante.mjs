import { writeFileSync } from "node:fs"; import { rasante } from "./rasante.mjs";
writeFileSync(new URL("rasante.json",import.meta.url), JSON.stringify({ depois: true, folga: .035, rota: Array.from({ length: 53 }, (_, i) => rasante(104-i,.075)) }));
