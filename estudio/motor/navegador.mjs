// Abre o navegador configurado com o puppeteer-core já instalado. Usa a placa de vídeo se houver.
import { createRequire } from "node:module";
import { config } from "../configuracao.mjs";
export const abrir = () => createRequire(import.meta.url)(config("puppeteer")).launch({
  executablePath: config("navegador"), headless: true, protocolTimeout: 600000,
  args: ["--no-sandbox", "--force-color-profile=srgb", "--hide-scrollbars", "--ignore-gpu-blocklist",
    ...(process.env.SEM_GPU ? ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] : ["--enable-gpu", "--disable-gpu-sandbox", ...(process.env.EXTRA?.split(" ") ?? []), "--use-angle=" + (process.env.ANGLE ?? "gl-egl")])] });
