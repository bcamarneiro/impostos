// Capturas de três páginas (início, simulador e uma ficha) a 360 e 1280 px,
// nos dois temas (claro e escuro). O tema fixa-se no localStorage antes de a
// página carregar (o Base.astro lê-o e põe data-tema). Saem em
// ../capturas/temas/{claro,escuro}/{360,1280}/{nome}.png e o script falha se
// alguma faltar.
import { mkdirSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { chromium } from 'playwright';

const aqui = dirname(fileURLToPath(import.meta.url));
const dist = join(aqui, 'dist');
const saida = join(aqui, '..', 'capturas', 'temas');

const paginas = [
  { ficheiro: 'index.html', nome: 'inicio' },
  { ficheiro: 'simulador/index.html', nome: 'simulador' },
  { ficheiro: 'imposto/irs/index.html', nome: 'ficha-irs' },
];
const temas = ['claro', 'escuro'];
const larguras = [360, 1280];

const browser = await chromium.launch({ channel: 'chromium' });
const feitas = [];
for (const tema of temas) {
  for (const l of larguras) {
    mkdirSync(join(saida, tema, String(l)), { recursive: true });
  }
  for (const p of paginas) {
    const context = await browser.newContext({ viewport: { width: 360, height: 800 } });
    await context.addInitScript((t) => {
      try { localStorage.setItem('tema', t); } catch (e) {}
    }, tema);
    const page = await context.newPage();
    await page.goto(pathToFileURL(join(dist, p.ficheiro)).href);
    for (const l of larguras) {
      await page.setViewportSize({ width: l, height: 800 });
      const destino = join(saida, tema, String(l), `${p.nome}.png`);
      await page.screenshot({ path: destino, fullPage: true });
      feitas.push(destino);
    }
    await context.close();
  }
}
await browser.close();

const falta = feitas.filter((f) => !existsSync(f));
if (falta.length) {
  console.log(`FALTAM ${falta.length}: ${falta.join(', ')}`);
  process.exit(1);
}
console.log(`OK ${feitas.length} capturas (3 páginas × 2 temas × 2 larguras)`);
