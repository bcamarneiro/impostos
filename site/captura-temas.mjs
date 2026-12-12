// Capturas de todas as páginas do dist (cada */index.html, mais o 404 se abrir
// limpo por file://) a 320, 390, 1024 e 1440 px, nos dois temas (claro e
// escuro). O tema fixa-se no localStorage antes de a página carregar (o
// Base.astro lê-o e põe data-tema). Saem em
// ../capturas/temas/{claro,escuro}/{320,390,1024,1440}/{nome}.png.
// Falha (exit 1) se: scrollWidth > largura da janela, houver pageerror ou
// console error, ou faltar algum PNG. Cada problema diz página, largura e tema.
import { mkdirSync, existsSync } from 'node:fs';
import { join, dirname, relative, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { readdirSync, statSync } from 'node:fs';
import { chromium } from 'playwright';

const aqui = dirname(fileURLToPath(import.meta.url));
const dist = join(aqui, 'dist');
const saida = join(aqui, '..', 'capturas', 'temas');

// Todos os index.html do dist, em caminhos relativos ao dist.
function achaPaginas(pasta) {
  const achadas = [];
  for (const nome of readdirSync(pasta)) {
    const caminho = join(pasta, nome);
    if (statSync(caminho).isDirectory()) achadas.push(...achaPaginas(caminho));
    else if (nome === 'index.html') achadas.push(relative(dist, caminho));
  }
  return achadas.sort();
}

const paginas = achaPaginas(dist).map((ficheiro) => {
  const pasta = ficheiro.split(sep).slice(0, -1).join('-');
  return { ficheiro, nome: pasta || 'inicio' };
});
const temas = ['claro', 'escuro'];
const larguras = [320, 390, 1024, 1440];

const browser = await chromium.launch({ channel: 'chromium' });
const feitas = [];
const problemas = [];
const distUrl = pathToFileURL(dist).href;
let ignorados = 0;
for (const tema of temas) {
  for (const l of larguras) {
    mkdirSync(join(saida, tema, String(l)), { recursive: true });
  }
  for (const p of paginas) {
    const context = await browser.newContext({ viewport: { width: 320, height: 800 } });
    await context.addInitScript((t) => {
      try { localStorage.setItem('tema', t); } catch (e) {}
    }, tema);
    const page = await context.newPage();
    const onde = (l) => `${p.ficheiro} a ${l} px, tema ${tema}`;
    let largura = 320;
    page.on('pageerror', (e) => problemas.push(`pageerror: ${onde(largura)}: ${e.message}`));
    page.on('console', (m) => {
      if (m.type() !== 'error') return;
      // Caminhos absolutos (/_astro/…, /favicon.svg) sob file:// apontam para a
      // raiz do disco, não para o dist: falham sem a página estar errada.
      // Só se ignora essa falha; uma em falta dentro do dist continua a contar.
      if (m.text().includes('ERR_FILE_NOT_FOUND') && !m.location().url.startsWith(distUrl)) {
        ignorados++;
        return;
      }
      problemas.push(`console error: ${onde(largura)}: ${m.text()}`);
    });
    await page.goto(pathToFileURL(join(dist, p.ficheiro)).href);
    for (const l of larguras) {
      largura = l;
      await page.setViewportSize({ width: l, height: 800 });
      const scroll = await page.evaluate(() => ({
        scroll: document.documentElement.scrollWidth,
        janela: window.innerWidth,
      }));
      if (scroll.scroll > scroll.janela) {
        problemas.push(`scroll horizontal: ${onde(l)} (${scroll.scroll} > ${scroll.janela})`);
      }
      const destino = join(saida, tema, String(l), `${p.nome}.png`);
      await page.screenshot({ path: destino, fullPage: true });
      feitas.push(destino);
    }
    await context.close();
  }
}
await browser.close();

const falta = feitas.filter((f) => !existsSync(f));
for (const f of falta) problemas.push(`PNG em falta: ${f}`);
if (problemas.length) {
  console.log(`FALHOU ${problemas.length}:`);
  for (const p of problemas) console.log(`  ${p}`);
  process.exit(1);
}
console.log(`OK ${feitas.length} capturas (${paginas.length} páginas × 2 temas × ${larguras.length} larguras)`);
if (ignorados) console.log(`(${ignorados} pedidos de recurso com caminho absoluto ignorados: file:// não os resolve)`);
