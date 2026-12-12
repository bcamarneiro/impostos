// O suite de browser: abre o dist construído (servido por HTTP numa porta livre) no Chromium
// do Playwright e decide os três ERROs da crítica de 12/12 (01:55), que nenhum teste de
// ficheiro via:
//   simulador — constroi(dados).salarioMinimo é «920.00», a frase e o talão com 1200, «Abaixo
//               de 920,00 €» com 919, «Escreve o teu salário…» com o campo vazio;
//   marcador  — em tema escuro, nenhum mark com fundo em degradé tem stops transparent (o
//               marcador tem de cobrir a caixa toda do número);
//   scroll    — a 320, 900, 1024 e 1100, em todas as páginas do dist, scrollWidth ≤ innerWidth.
// Imprime uma linha «RESULTADO: {json}» com as falhas por bloco; o test_browser.py confere.
import { createServer } from "node:http";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, extname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), "..");
const DIST = join(RAIZ, "site", "dist");
const { chromium } = await import(
  pathToFileURL(join(RAIZ, "site", "node_modules", "playwright", "index.mjs")).href
);

const TIPOS = {
  ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript",
  ".mjs": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml",
  ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".ico": "image/x-icon",
  ".woff": "font/woff", ".woff2": "font/woff2", ".xml": "application/xml",
  ".txt": "text/plain", ".webmanifest": "application/manifest+json",
};

// Todas as páginas do dist, por endereço («/» , «/imposto/iva/», «/404.html»).
function paginas(pasta = DIST, base = "") {
  const saida = [];
  for (const nome of readdirSync(pasta)) {
    const caminho = join(pasta, nome);
    if (statSync(caminho).isDirectory()) saida.push(...paginas(caminho, base + nome + "/"));
    else if (nome === "index.html") saida.push("/" + base);
    else if (nome.endsWith(".html")) saida.push("/" + base + nome);
  }
  return saida.sort();
}

const servidor = createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (p.endsWith("/")) p += "index.html";
  const f = join(DIST, p);
  if (!f.startsWith(DIST) || !existsSync(f) || statSync(f).isDirectory()) {
    res.writeHead(404);
    res.end();
    return;
  }
  res.writeHead(200, { "Content-Type": TIPOS[extname(f)] || "application/octet-stream" });
  res.end(readFileSync(f));
});
await new Promise((ok) => servidor.listen(0, "127.0.0.1", ok));
const base = `http://127.0.0.1:${servidor.address().port}`;

const falhas = { simulador: [], marcador: [], scroll: [] };
const contagem = { paginas: 0, marcas_com_degrade: 0, marcas_em_soma_e_impostos: 0 };
const norma = (t) => t.replace(/\u00a0/g, " ").trim();
// O Chromium do Hermes (o que o Playwright 1.58 não acha sozinho nesta máquina: pede o
// chromium_headless_shell-1208, que não existe). Sem a variável, usa o do Playwright.
const navegador = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || undefined,
  args: ["--no-sandbox"],
});
const todas = paginas();
contagem.paginas = todas.length;

// ---------- simulador ----------
async function simulador() {
  const ctx = await navegador.newContext();
  const pag = await ctx.newPage();
  const erros = [];
  pag.on("pageerror", (e) => erros.push(e.message));
  await pag.goto(base + "/simulador/", { waitUntil: "load" });
  const ok = (cond, msg) => { if (!cond) falhas.simulador.push(msg); };
  const escreve = async (v) => { await pag.fill("#salario", v); await pag.waitForTimeout(700); };
  const frase = async () => norma(await pag.locator(".frase").textContent());

  const minimo = await pag.evaluate(() =>
    constroi(JSON.parse(document.querySelector("[data-fontes]").textContent)).salarioMinimo);
  ok(minimo === "920.00", `constroi(dados).salarioMinimo é ${JSON.stringify(minimo)}, o certo é "920.00"`);

  await escreve("1200");
  const f1 = await frase();
  ok(!f1.startsWith("Abaixo"), `com 1200 a frase diz «${f1}»`);
  const valores = await pag.$$eval("[data-total], [data-valor]", (els) =>
    els.map((e) => e.textContent.replace(/\u00a0/g, " ").trim()));
  ok(valores.some((v) => /[1-9]/.test(v)), `com 1200 o talão só mostra zeros: ${valores.join(" | ")}`);

  await escreve("919");
  const f2 = await frase();
  ok(f2 === "Abaixo de 920,00 € não simulamos.", `com 919 a frase diz «${f2}»`);

  await escreve("");
  const f3 = await frase();
  ok(f3.startsWith("Escreve o teu salário"), `com o campo vazio a frase diz «${f3}»`);

  ok(erros.length === 0, `erros de script no simulador: ${erros.join(" / ")}`);
  await ctx.close();
}

// ---------- marcador à noite ----------
async function marcador() {
  const ctx = await navegador.newContext({ colorScheme: "dark" });
  const pag = await ctx.newPage();
  for (const url of todas) {
    await pag.goto(base + url, { waitUntil: "load" });
    // Só os marks grandes (corpo de número, ≥ 30 px): as marcas de texto dos componentes
    // (12–88 %) são de propósito e ficam de fora.
    const marcas = await pag.$$eval("mark", (els) =>
      els.map((e) => ({
        texto: e.textContent.trim().slice(0, 30),
        fundo: getComputedStyle(e).backgroundImage,
        tamanho: parseFloat(getComputedStyle(e).fontSize),
      })).filter((m) => m.tamanho >= 30));
    const degrades = marcas.filter((m) => m.fundo.includes("gradient"));
    contagem.marcas_com_degrade += degrades.length;
    if (url === "/soma/" || url.startsWith("/imposto/")) {
      contagem.marcas_em_soma_e_impostos += marcas.length;
      if (url === "/soma/" && marcas.length === 0) falhas.marcador.push(`${url}: sem nenhum mark — o teste não vê o marcador`);
    }
    for (const m of degrades) {
      if (/rgba\(0, 0, 0, 0\)|transparent/.test(m.fundo)) {
        falhas.marcador.push(`${url} «${m.texto}» à noite: fundo com stops transparent: ${m.fundo}`);
      }
    }
  }
  await ctx.close();
}

// ---------- scroll ----------
async function scroll() {
  for (const largura of [320, 900, 1024, 1100]) {
    const ctx = await navegador.newContext({ viewport: { width: largura, height: 800 } });
    const pag = await ctx.newPage();
    for (const url of todas) {
      await pag.goto(base + url, { waitUntil: "load" });
      const r = await pag.evaluate(() => ({
        sw: document.documentElement.scrollWidth, iw: window.innerWidth,
      }));
      if (r.sw > r.iw) falhas.scroll.push(`${url} a ${largura}: scrollWidth ${r.sw} > ${r.iw}`);
    }
    await ctx.close();
  }
}

try {
  await simulador();
  await marcador();
  await scroll();
} finally {
  await navegador.close();
  servidor.close();
}
console.log("RESULTADO: " + JSON.stringify({ falhas, contagem }));
