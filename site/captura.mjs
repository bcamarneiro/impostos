// Captura PNG de cada página do dist/ a 360 e 1280 px de largura (página
// inteira) para ../capturas/{360,1280}/, e falha se alguma página tiver
// scroll horizontal a 360 px (a regra «lê-se no telemóvel primeiro»).
import { readdirSync, mkdirSync } from 'node:fs';
import { join, relative, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { chromium } from 'playwright';

const aqui = dirname(fileURLToPath(import.meta.url));
const dist = join(aqui, 'dist');
const saida = join(aqui, '..', 'capturas');

// páginas do dist/: todos os index.html
function lista(dir) {
  const ficheiros = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) ficheiros.push(...lista(p));
    else if (e.name === 'index.html') ficheiros.push(p);
  }
  return ficheiros.sort();
}

// dist/imposto/combustiveis/index.html → rota /imposto/combustiveis → imposto-combustiveis.png
function rotaDe(ficheiro) {
  const r = relative(dist, ficheiro).replace(/(^|\/)index\.html$/, '');
  return r ? '/' + r : '/';
}
function nomeDe(rota) {
  return (rota === '/' ? 'index' : rota.slice(1).replace(/\//g, '-')) + '.png';
}

const paginas = lista(dist);
const larguras = [360, 1280];
mkdirSync(join(saida, '360'), { recursive: true });
mkdirSync(join(saida, '1280'), { recursive: true });

const browser = await chromium.launch({ channel: 'chromium' });
const page = await browser.newPage({ viewport: { width: 360, height: 800 } });
for (const ficheiro of paginas) {
  const rota = rotaDe(ficheiro);
  const nome = nomeDe(rota);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto(pathToFileURL(ficheiro).href);
  const largura = await page.evaluate(() => document.documentElement.scrollWidth);
  if (largura > 361) {
    console.log(`scroll horizontal a 360: ${rota} (${largura} px)`);
    await browser.close();
    process.exit(1);
  }
  for (const l of larguras) {
    await page.setViewportSize({ width: l, height: 800 });
    await page.screenshot({ path: join(saida, String(l), nome), fullPage: true });
    console.log(`${l}/${nome}`);
  }
}
await browser.close();
console.log(`OK ${paginas.length * 2} capturas (${paginas.length} páginas × 2 larguras), scroll horizontal a 360: 0`);
