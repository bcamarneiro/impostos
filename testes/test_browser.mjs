// O suite de browser: abre o dist construído (servido por HTTP numa porta livre) no Chromium
// do Playwright e decide os três ERROs da crítica de 12/12 (01:55), que nenhum teste de
// ficheiro via:
//   simulador — constroi(dados).salarioMinimo é «920.00», a frase e o talão com 1200, «Abaixo
//               de 920,00 €» com 919, «Escreve o teu salário…» com o campo vazio;
//   marcador  — em tema escuro, nenhum mark com fundo em degradé tem stops transparent (o
//               marcador tem de cobrir a caixa toda do número);
//   scroll    — a 320, 900, 1024, 1100 e 1440, em todas as páginas do dist, scrollWidth ≤ innerWidth;
//   h1        — a 900–1440 (nos dois temas) o texto do h1 não entra no .palco das fichas nem no
//               .talao-dia da home.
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

const falhas = { simulador: [], marcador: [], scroll: [], h1: [], cabecalho: [], alvos: [], h1_linhas: [], depois: [], quadrados: [], talao: [], ficha: [], despesa_valores: [] };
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
// Abre a página e espera pelas fontes: sem isto, as medidas (scroll, h1) apanham o texto antes
// da fonte e a largura da palavra muda.
async function abre(pag, url) {
  await pag.goto(base + url, { waitUntil: "load" });
  await pag.evaluate(() => document.fonts.ready);
}

// ---------- simulador ----------
async function simulador() {
  const ctx = await navegador.newContext();
  const pag = await ctx.newPage();
  const erros = [];
  pag.on("pageerror", (e) => erros.push(e.message));
  await abre(pag, "/simulador/");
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

  // A ferramenta dos agentes (WebMCP), com um modelContext a fingir: a mesma conta do ecrã,
  // as mesmas recusas, e a página fica como estava.
  const agente = await ctx.newPage();
  agente.on("pageerror", (e) => erros.push(`com WebMCP: ${e.message}`));
  await agente.addInitScript(() => Object.defineProperty(document, "modelContext", {
    value: { registerTool: (f) => { window.ferramenta = f; return Promise.resolve(); } },
  }));
  await abre(agente, "/simulador/");
  const pede = (dados) => agente.evaluate((d) => window.ferramenta.execute(d), dados);
  for (const ligado of [false, true]) {
    await agente.fill("#salario", "1234.56");
    await agente.setChecked("#tenho-carro", ligado);
    await agente.setChecked("#tenho-casa", ligado);
    await agente.waitForTimeout(700);
    const ecra = await agente.evaluate(() => ({
      por100: document.querySelector("[data-impostos-em-100]").textContent,
      ...Object.fromEntries([...document.querySelectorAll("[data-valor]")].map((e) => [
        e.dataset.valor, Number(e.textContent.replace(/[^\d,]/g, "").replace(",", ".")),
      ])),
    }));
    const r = await pede({ salario_bruto_mensal: 1234.56, tem_carro: ligado, tem_casa: ligado });
    const e = r.euros_por_ano;
    const par = {
      irs: e.irs, "ss-tua": e.seguranca_social_do_trabalhador, "ss-patrao": e.seguranca_social_do_patrao,
      iva: e.iva_do_que_gasta, isp: e.isp, iuc: e.iuc, imi: e.imi,
      por100: String(r.impostos_em_cada_100_euros_de_custo).replace(".", ","),
    };
    for (const [k, v] of Object.entries(par))
      ok(ecra[k] === v, `WebMCP com carro/casa=${ligado}: ${k} dá ${v}, o ecrã ${ecra[k]}`);
    ok((e.isp > 0 && e.iuc > 0 && e.imi > 0) === ligado, `WebMCP com carro/casa=${ligado}: isp, iuc ou imi errados`);
  }
  for (const mau of [919, 100001, -5, 1200.123, "1200", null, undefined]) {
    const r = await pede({ salario_bruto_mensal: mau });
    ok(r.erro && !r.euros_por_ano, `WebMCP com ${mau}: devia recusar`);
  }
  ok(await agente.inputValue("#salario") === "1234.56", "WebMCP: a ferramenta mexeu no salário da página");

  // No início: a mesma ferramenta, com as mesmas respostas; sem WebMCP o ficheiro nem se pede.
  for (const [quem, com] of [[pag, false], [agente, true]]) {
    const pedidos = [];
    const aponta = (r) => { if (r.url().includes("ferramenta.js")) pedidos.push(r.url()); };
    quem.on("request", aponta);
    const pedir = [[1234.56, false], [1234.56, true], [920, false], [100000, true], [919, false], ["1200", false]]
      .map(([n, x]) => ({ salario_bruto_mensal: n, tem_carro: x, tem_casa: x }));
    const doSimulador = com ? await Promise.all(pedir.map(pede)) : null;
    await abre(quem, "/");
    if (com) {
      await quem.waitForFunction(() => window.ferramenta, null, { timeout: 5000 }).catch(() => {});
      ok(await quem.evaluate(() => !!window.ferramenta), "WebMCP no início: a ferramenta não se registou");
      const doInicio = await Promise.all(pedir.map(pede));
      ok(JSON.stringify(doInicio) === JSON.stringify(doSimulador), "WebMCP no início: respostas diferentes das do simulador");
      ok(doInicio[0].pagina === `${base}/simulador/`, `WebMCP no início: pagina é ${doInicio[0].pagina}`);
    } else await quem.waitForTimeout(500);
    ok(pedidos.length === (com ? 1 : 0), `início com WebMCP=${com}: ${pedidos.length} pedidos a ferramenta.js`);
    quem.off("request", aponta);
  }

  ok(erros.length === 0, `erros de script no simulador: ${erros.join(" / ")}`);
  await ctx.close();
}

// ---------- marcador à noite ----------
async function marcador() {
  const ctx = await navegador.newContext({ colorScheme: "dark" });
  const pag = await ctx.newPage();
  for (const url of todas) {
    await abre(pag, url);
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
  for (const largura of [320, 900, 1024, 1100, 1440]) {
    const ctx = await navegador.newContext({ viewport: { width: largura, height: 800 } });
    const pag = await ctx.newPage();
    for (const url of todas) {
      await abre(pag, url);
      const r = await pag.evaluate(() => ({
        sw: document.documentElement.scrollWidth, iw: window.innerWidth,
      }));
      if (r.sw > r.iw) falhas.scroll.push(`${url} a ${largura}: scrollWidth ${r.sw} > ${r.iw}`);
    }
    await ctx.close();
  }
}

// ---------- h1 no recibo ----------
// O h1 não pode entrar no .palco (fichas) nem no .talao-dia (home): a palavra longa fica
// dentro da coluna do papel. Mede só a caixa do texto (Range sobre o h1) contra a do recibo.
async function h1() {
  const alvos = [
    ...["/imposto/seguranca-social-patrao/", "/imposto/seguranca-social-trabalhador/", "/imposto/iuc/"]
      .map((url) => ({ url, seletor: ".palco" })),
    { url: "/", seletor: ".talao-dia" },
  ];
  for (const tema of ["light", "dark"]) {
    for (const largura of [900, 1024, 1100, 1440]) {
      const ctx = await navegador.newContext({
        viewport: { width: largura, height: 800 }, colorScheme: tema,
      });
      const pag = await ctx.newPage();
      for (const { url, seletor } of alvos) {
        await abre(pag, url);
        const r = await pag.evaluate((sel) => {
          const h1 = document.querySelector("h1");
          const caixa = document.querySelector(sel);
          if (!h1 || !caixa) return null;
          const texto = document.createRange();
          texto.selectNodeContents(h1);
          const c = caixa.getBoundingClientRect();
          // Sobreposição a dois eixos: cada rect do texto (linha a linha) contra a caixa do recibo.
          let ox = 0, oy = 0;
          for (const t of texto.getClientRects()) {
            const dx = Math.min(t.right, c.right) - Math.max(t.left, c.left);
            const dy = Math.min(t.bottom, c.bottom) - Math.max(t.top, c.top);
            if (dx > 0 && dy > 0) { ox = Math.max(ox, dx); oy = Math.max(oy, dy); }
          }
          return { ox: Math.round(ox), oy: Math.round(oy) };
        }, seletor);
        if (r === null) {
          falhas.h1.push(`${url} a ${largura} (${tema}): sem h1 ou sem ${seletor}`);
        } else if (r.ox > 0 && r.oy > 0) {
          falhas.h1.push(`${url} a ${largura} (${tema}): o h1 entra no ${seletor} ` +
            `em ${r.ox} px × ${r.oy} px`);
        }
      }
      await ctx.close();
    }
  }
}

// ---------- cabeçalho a 1440 (R2): o tema na linha do logótipo, o menu por baixo ----------
async function cabecalho() {
  for (const tema of ["light", "dark"]) {
    const ctx = await navegador.newContext({ viewport: { width: 1440, height: 800 }, colorScheme: tema });
    const pag = await ctx.newPage();
    await abre(pag, "/");
    const r = await pag.evaluate(() => {
      const caixa = (sel) => { const e = document.querySelector(sel); return e ? e.getBoundingClientRect() : null; };
      const marca = caixa(".cab-marca"), tema = caixa(".tema-botao"), menu = caixa(".cab-menu nav");
      return marca && tema && menu ? {
        temaTop: tema.top, marcaTop: marca.top, marcaBottom: marca.bottom, menuTop: menu.top,
      } : null;
    });
    if (r === null) {
      falhas.cabecalho.push(`/ a 1440 (${tema}): sem .cab-marca, .tema-botao ou .cab-menu nav`);
    } else {
      if (Math.abs(r.temaTop - r.marcaTop) > 10) {
        falhas.cabecalho.push(`/ a 1440 (${tema}): o botão do tema começa em ${Math.round(r.temaTop)} px, ` +
          `a marca em ${Math.round(r.marcaTop)} px (têm de estar na mesma linha, ±10 px)`);
      }
      if (r.menuTop <= r.marcaBottom) {
        falhas.cabecalho.push(`/ a 1440 (${tema}): o menu começa em ${Math.round(r.menuTop)} px, ` +
          `dentro da marca (que acaba em ${Math.round(r.marcaBottom)} px)`);
      }
    }
    await ctx.close();
  }
}

// ---------- alvos de toque a 390 (R11): «Menu» e botão do tema com 44 px ----------
async function alvos() {
  const ctx = await navegador.newContext({ viewport: { width: 390, height: 800 } });
  const pag = await ctx.newPage();
  await abre(pag, "/");
  const r = await pag.evaluate(() => {
    const medida = (sel) => { const e = document.querySelector(sel); if (!e) return null; const c = e.getBoundingClientRect(); return { w: c.width, h: c.height }; };
    return { tema: medida(".tema-botao"), menu: medida(".cab-menu summary") };
  });
  for (const [nome, m] of [[".tema-botao", r.tema], [".cab-menu summary", r.menu]]) {
    if (m === null) { falhas.alvos.push(`/ a 390: sem ${nome}`); continue; }
    if (m.w < 44 || m.h < 44) {
      falhas.alvos.push(`/ a 390: ${nome} tem ${Math.round(m.w)}×${Math.round(m.h)} px, o mínimo é 44×44`);
    }
  }
  await ctx.close();
}

// ---------- h1 da home: ≤ 2 linhas e sem palavra órfã (R3), a 1024 e a 1440 ----------
// Agrupa os caracteres do h1 por linha (a partir da posição vertical de cada um) e
// olha às palavras de cada linha.
async function h1Linhas() {
  for (const largura of [1024, 1440]) {
    const ctx = await navegador.newContext({ viewport: { width: largura, height: 800 } });
    const pag = await ctx.newPage();
    await abre(pag, "/");
    const linhas = await pag.evaluate(() => {
      const h1 = document.querySelector("h1");
      if (!h1) return null;
      const grupos = [];
      const anda = document.createTreeWalker(h1, NodeFilter.SHOW_TEXT);
      let no;
      while ((no = anda.nextNode())) {
        for (let i = 0; i < no.length; i++) {
          const ch = no.data[i];
          if (/\s/.test(ch)) continue;
          const r = document.createRange();
          r.setStart(no, i);
          r.setEnd(no, i + 1);
          const c = r.getBoundingClientRect();
          if (c.width === 0 && c.height === 0) continue;
          let g = grupos.find((x) => Math.abs(x.top - c.top) < 10);
          if (!g) { g = { top: c.top, texto: "" }; grupos.push(g); }
          g.texto += ch;
        }
      }
      return grupos.sort((a, b) => a.top - b.top).map((g) => g.texto);
    });
    if (linhas === null) {
      falhas.h1_linhas.push(`/ a ${largura}: sem h1`);
    } else {
      if (linhas.length > 2) {
        falhas.h1_linhas.push(`/ a ${largura}: o h1 tem ${linhas.length} linhas (${linhas.join(" / ")}), o máximo é 2`);
      }
      for (const l of linhas) {
        if (l.length <= 3 && linhas.length > 1) {
          falhas.h1_linhas.push(`/ a ${largura}: a linha «${l}» é uma palavra isolada de ≤ 3 letras`);
        }
      }
    }
    await ctx.close();
  }
}

// ---------- pílulas colam-se ao texto de apoio (R4): ≤ 48 px a 1440 ----------
async function depois() {
  const ctx = await navegador.newContext({ viewport: { width: 1440, height: 800 } });
  const pag = await ctx.newPage();
  await abre(pag, "/");
  const d = await pag.evaluate(() => {
    const dica = document.querySelector(".inicio-dia .dica");
    const dep = document.querySelector(".inicio-dia .depois");
    if (!dica || !dep) return null;
    return dep.getBoundingClientRect().top - dica.getBoundingClientRect().bottom;
  });
  if (d === null) falhas.depois.push(`/ a 1440: sem .dica ou .depois`);
  else if (d > 48) falhas.depois.push(`/ a 1440: vão de ${Math.round(d)} px entre a .dica e o .depois (máximo 48)`);
  await ctx.close();
}

// ---------- quadrados da despesa (N1) ----------
// Os quadrados são papel sobre a tinta: nem branco puro. Com a noite, o painel não muda,
// por isso o mesmo valor nos dois temas. A legenda (.ref) tem de ser legível sobre o painel.
async function quadrados() {
  for (const tema of ["light", "dark"]) {
    const ctx = await navegador.newContext({ viewport: { width: 1440, height: 800 }, colorScheme: tema });
    const pag = await ctx.newPage();
    await abre(pag, "/despesa/");
    const r = await pag.evaluate(() => ({
      quadrados: [...document.querySelectorAll(".quadrado")].map((e) => getComputedStyle(e).backgroundColor),
      palco: getComputedStyle(document.querySelector(".palco")).backgroundColor,
      refs: [...document.querySelectorAll(".ref")].map((e) => getComputedStyle(e).color),
    }));
    if (r.quadrados.length === 0) falhas.quadrados.push(`/despesa/ (${tema}): sem .quadrado`);
    for (const cor of r.quadrados) {
      if (cor !== "rgb(227, 231, 235)") {
        falhas.quadrados.push(`/despesa/ (${tema}): quadrado com fundo ${cor}, o certo é rgb(227, 231, 235)`);
        break;
      }
    }
    for (const cor of r.refs) {
      if (cor === r.palco) falhas.quadrados.push(`/despesa/ (${tema}): legenda .ref com a cor do palco (${cor})`);
    }
    await ctx.close();
  }
}

// ---------- talão do simulador (R7) ----------
// Uma linha de cabeçalho dentro do .papel, antes da lista, com «gastas» e «IVA» alinhados
// (bordos direitos, ±8 px) às colunas dos valores do primeiro li.
async function talao() {
  const ctx = await navegador.newContext({ viewport: { width: 390, height: 800 } });
  const pag = await ctx.newPage();
  await abre(pag, "/simulador/");
  const r = await pag.evaluate(() => {
    const papel = document.querySelector(".talao .papel");
    const cab = papel && papel.querySelector(".cabecalho");
    const ol = papel && papel.querySelector("ol");
    const primeiro = ol && ol.querySelector("li");
    if (!cab || !ol || !primeiro) return null;
    const celulas = [...cab.children];
    const direita = (el) => (el ? el.getBoundingClientRect().right : null);
    return {
      antesDaLista: !!(cab.compareDocumentPosition(ol) & Node.DOCUMENT_POSITION_FOLLOWING),
      texto: celulas.length >= 2 ? [celulas[0].textContent.trim(), celulas[celulas.length - 1].textContent.trim()] : [],
      gasto: celulas.length >= 2 ? direita(celulas[0]) : null,
      iva: celulas.length >= 2 ? direita(celulas[celulas.length - 1]) : null,
      euros: direita(primeiro.querySelector(".euros")),
      ivaValor: direita(primeiro.querySelector(".iva")),
    };
  });
  if (r === null) {
    falhas.talao.push("/simulador/: falta a linha de cabeçalho .cabecalho no .talao .papel");
  } else {
    if (!r.antesDaLista) falhas.talao.push("o cabeçalho do talão não está antes da lista <ol>");
    if (r.texto[0] !== "gastas" || r.texto[1] !== "IVA") {
      falhas.talao.push(`o cabeçalho diz ${JSON.stringify(r.texto)}, o certo é ["gastas", "IVA"]`);
    }
    if (Math.abs(r.gasto - r.euros) > 8) falhas.talao.push(`«gastas» a ${r.gasto} px, os euros a ${r.euros} px`);
    if (Math.abs(r.iva - r.ivaValor) > 8) falhas.talao.push(`«IVA» a ${r.iva} px, o IVA da linha a ${r.ivaValor} px`);
  }
  await ctx.close();
}

// ---------- ficha da Segurança Social (N2) ----------
// A uma largura em que os cartões ficam sozinhos na linha: cada número com no máximo 360 px
// (não estica à largura toda), e cada pergunta sem espaço morto por baixo do último elemento.
async function ficha() {
  const ctx = await navegador.newContext({ viewport: { width: 1024, height: 800 }, colorScheme: "dark" });
  const pag = await ctx.newPage();
  await abre(pag, "/imposto/seguranca-social-trabalhador/");
  const r = await pag.evaluate(() => ({
    numeros: [...document.querySelectorAll("li.numero")].map((l) => l.getBoundingClientRect().width),
    perguntas: [...document.querySelectorAll(".perguntas .pergunta")].map((p) => {
      const ultimo = p.lastElementChild;
      return ultimo ? p.getBoundingClientRect().bottom - ultimo.getBoundingClientRect().bottom : null;
    }),
  }));
  if (r.numeros.length === 0) falhas.ficha.push("sem li.numero na ficha");
  for (const w of r.numeros) {
    if (w > 360) {
      falhas.ficha.push(`li.numero com ${Math.round(w)} px de largura (máximo 360)`);
      break;
    }
  }
  if (r.perguntas.length === 0) falhas.ficha.push("sem .pergunta na ficha");
  r.perguntas.forEach((folga, i) => {
    if (folga === null || folga > 26) falhas.ficha.push(`pergunta ${i + 1}: ${folga} px de espaço por baixo do último elemento (máximo 26)`);
  });
  await ctx.close();
}

// ---------- valores da despesa nos quadrados (ERRO 1 do lote 4) ----------
// A 320 e a 390 os valores dos quadrados grandes (.dentro) não podem sair da borda direita
// do quadrado (+1 px), e os 11 valores têm de aparecer no texto da página (dentro do quadrado
// ou na legenda), com NBSP entre grupos, como o mostraValor escreve.
async function despesa_valores() {
  const esperados = [
    "22\u00a0288\u00a0200\u00a0000", "12\u00a0416\u00a0100\u00a0000", "8\u00a0954\u00a0500\u00a0000",
    "7\u00a0447\u00a0600\u00a0000", "5\u00a0846\u00a0300\u00a0000", "3\u00a0216\u00a0300\u00a0000",
    "1\u00a0422\u00a0300\u00a0000", "966\u00a0900\u00a0000", "874\u00a0900\u00a0000",
    "542\u00a0200\u00a0000", "63\u00a0300\u00a0000",
  ];
  for (const largura of [320, 390, 1024, 1440]) {
    const ctx = await navegador.newContext({ viewport: { width: largura, height: 800 }, colorScheme: "light" });
    const pag = await ctx.newPage();
    await abre(pag, "/despesa/");
    const r = await pag.evaluate(() => {
      const estouros = [];
      for (const area of document.querySelectorAll(".dentro")) {
        const quadrado = area.querySelector(".quadrado");
        const valor = area.querySelector(".valor");
        if (!quadrado || !valor || valor.getClientRects().length === 0) continue;
        const sai = valor.getBoundingClientRect().right - quadrado.getBoundingClientRect().right;
        if (sai > 1) estouros.push({ id: area.id, px: Math.round(sai) });
      }
      return { estouros, texto: document.body.textContent };
    });
    for (const { id, px } of r.estouros) {
      falhas.despesa_valores.push(`/despesa/ a ${largura}: o valor de ${id} sai ${px} px do quadrado`);
    }
    const em_falta = esperados.filter((v) => !r.texto.includes(v));
    if (em_falta.length) {
      falhas.despesa_valores.push(`/despesa/ a ${largura}: não aparecem no texto: ${em_falta.join(" | ")}`);
    }
    await ctx.close();
  }
}

try {
  await simulador();
  await marcador();
  await scroll();
  await h1();
  await cabecalho();
  await alvos();
  await h1Linhas();
  await depois();
  await quadrados();
  await talao();
  await ficha();
  await despesa_valores();
} finally {
  await navegador.close();
  servidor.close();
}
console.log("RESULTADO: " + JSON.stringify({ falhas, contagem }));
