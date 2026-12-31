// As páginas em Markdown, para quem as lê sem browser (agentes, leitores de
// texto): ao lado de cada index.html do dist fica um index.html.md com o
// mesmo <main>. Corre no fim da build e lê o HTML já feito, por isso o
// texto e os números são sempre os da página. Com URL_SITE escreve também
// o llms.txt (llmstxt.org), o índice destas versões, e as ligações saem
// absolutas. O HTML lê-se no Chromium do seo.mjs, com o DOMParser: os
// scripts das páginas não correm.
import { readFileSync, readdirSync, writeFileSync, existsSync } from "node:fs";
import { join, relative, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const aqui = dirname(fileURLToPath(import.meta.url));
const dist = join(aqui, "dist");
const urlSite = (process.env.URL_SITE ?? "").replace(/\/+$/, "");
const base = (process.env.BASE_PATH ?? "").replace(/^\/+|\/+$/g, "");
const raiz = `${urlSite}${base ? `/${base}` : ""}/`;

function lista(dir) {
  const ficheiros = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) ficheiros.push(...lista(p));
    else if (e.name === "index.html") ficheiros.push(p);
  }
  return ficheiros.sort();
}

// Corre dentro do browser: recebe o HTML, devolve título, descrição e Markdown.
function converte({ html, urlSite, pagina }) {
  const doc = new DOMParser().parseFromString(html, "text/html");
  const main = doc.querySelector("main");

  // No simulador, os resultados só existem depois de o script fazer a conta:
  // no HTML estão a zero, e um zero em texto lia-se como um número.
  const simulador = main.querySelector(".simulador");
  if (simulador) {
    for (const e of simulador.querySelectorAll(".contas, .custo, .talao")) e.remove();
    const aviso = doc.createElement("p");
    aviso.innerHTML = `As contas fazem-se na página, com o teu salário: <a href="${pagina}">abrir o simulador</a>.`;
    simulador.querySelector(".entrada").after(aviso);
  }

  // .so-estreito: linhas que o CSS só mostra no telemóvel, repetidas de outro sítio.
  const FORA = "script, style, svg, input, button, hr, [hidden], [aria-hidden='true'], .so-estreito";
  const BLOCOS = new Set(
    ("ADDRESS ARTICLE ASIDE BLOCKQUOTE DD DETAILS DIV DL DT FIGCAPTION FIGURE FOOTER H1 H2 H3 H4 " +
      "HEADER LI NAV OL P SECTION SUMMARY TABLE UL").split(" "),
  );
  const limpa = (t) => t.replace(/\s+/g, " ").trim();
  const temBloco = (e) => [...e.querySelectorAll("*")].some((x) => BLOCOS.has(x.tagName));

  function emLinha(no) {
    if (no.nodeType === Node.TEXT_NODE) return no.data.replace(/([\\*_`[\]<])/g, "\\$1");
    if (no.nodeType !== Node.ELEMENT_NODE || no.matches(FORA)) return "";
    if (no.tagName === "BR") return " ";
    const texto = filhosEmLinha(no);
    if (no.tagName === "A") {
      let href = no.getAttribute("href") ?? "";
      if (href.startsWith("/")) href = urlSite + href;
      if (/[\s()]/.test(href)) href = `<${href}>`;
      return limpa(texto) ? `[${limpa(texto)}](${href})` : "";
    }
    if ((no.tagName === "STRONG" || no.tagName === "B") && limpa(texto)) return `**${limpa(texto)}**`;
    return texto;
  }

  // Dois elementos encostados (<mark>IUC</mark><mark>ISP</mark>) separam-se no
  // ecrã pelo CSS; aqui é preciso escrever a separação.
  function filhosEmLinha(no) {
    let saida = "";
    let anterior = null;
    for (const filho of no.childNodes) {
      const t = emLinha(filho);
      if (!t) continue;
      const encostados = anterior?.nodeType === 1 && filho.nodeType === 1;
      const colado = /^\s*[,.;:)»]/.test(t) || /[\s=(«]$/.test(saida) || /^\s/.test(t);
      if (encostados && !colado) saida += " · ";
      else if (t.startsWith("(") && anterior && !/\s$/.test(saida)) saida += " ";
      saida += t;
      anterior = filho;
    }
    return saida;
  }

  const recua = (t, n) => t.replace(/\n(?=[^\n])/g, "\n" + " ".repeat(n));

  function blocos(no) {
    const saida = [];
    let solto = [];
    const despeja = () => {
      const caixa = doc.createElement("span");
      caixa.append(...solto.map((x) => x.cloneNode(true)));
      const t = limpa(filhosEmLinha(caixa));
      if (t) saida.push(t);
      solto = [];
    };
    for (const filho of no.childNodes) {
      const elemento = filho.nodeType === Node.ELEMENT_NODE;
      if (elemento && filho.matches(FORA)) continue;
      if (!elemento || (!BLOCOS.has(filho.tagName) && !temBloco(filho))) {
        solto.push(filho);
        continue;
      }
      despeja();
      saida.push(...bloco(filho));
    }
    despeja();
    return saida;
  }

  function bloco(e) {
    const titulo = e.tagName.match(/^H([1-4])$/);
    if (titulo) return [`${"#".repeat(Number(titulo[1]))} ${limpa(filhosEmLinha(e))}`];
    if (e.tagName === "SUMMARY") {
      const t = limpa(filhosEmLinha(e));
      return t ? [`**${t.replace(/\*\*/g, "")}**`] : [];
    }
    if (e.tagName === "BLOCKQUOTE") return [`> ${blocos(e).join("\n\n").replace(/\n/g, "\n> ")}`];
    if (e.tagName === "UL" || e.tagName === "OL") {
      const itens = [...e.children]
        .filter((li) => !li.matches(FORA))
        .map((li, i) => {
          const marca = e.tagName === "OL" ? `${i + 1}. ` : "- ";
          return marca + recua(blocos(li).join("\n\n"), marca.length);
        });
      return itens.length ? [itens.join("\n")] : [];
    }
    if (e.tagName === "DL") {
      const linhas = [];
      for (const x of e.querySelectorAll("dt, dd")) {
        const t = limpa(filhosEmLinha(x));
        if (x.tagName === "DT") linhas.push(`- ${t}:`);
        else linhas[linhas.length - 1] += ` ${t}`;
      }
      return [linhas.join("\n")];
    }
    return blocos(e);
  }

  return {
    titulo: doc.querySelector('meta[property="og:title"]').content,
    descricao: doc.querySelector('meta[name="description"]').content,
    nome: doc.querySelector('meta[property="og:site_name"]').content,
    md: blocos(main).join("\n\n"),
  };
}

const browser = await chromium.launch({ channel: "chromium" });
const page = await browser.newPage();
const paginas = [];
for (const ficheiro of lista(dist)) {
  const caminho = relative(dist, ficheiro).replace(/index\.html$/, "");
  const pagina = raiz + caminho;
  const p = await page.evaluate(converte, { html: readFileSync(ficheiro, "utf-8"), urlSite, pagina });
  const origem = urlSite ? `Página: ${pagina}\n\n` : "";
  writeFileSync(`${ficheiro}.md`, `${origem}${p.md}\n`);
  // O mesmo texto no endereço curto que os agentes tentam: /index.md e /imposto/iuc.md.
  writeFileSync(join(dist, caminho ? `${caminho.replace(/\/$/, "")}.md` : "index.md"), `${origem}${p.md}\n`);
  paginas.push({ ...p, caminho });
}
await browser.close();

if (urlSite) {
  const { nome, descricao } = paginas.find((p) => p.caminho === "");
  const linha = (p) =>
    `- [${p.titulo.replace(` · ${nome}`, "")}](${raiz}${p.caminho}index.html.md): ${p.descricao}`;
  const fichas = paginas.filter((p) => p.caminho.startsWith("imposto/"));
  const outras = paginas.filter((p) => !p.caminho.startsWith("imposto/"));
  writeFileSync(
    join(dist, "llms.txt"),
    `# ${nome}\n\n> ${descricao}\n\n` +
      "Os números oficiais têm a fonte ao lado e os calculados mostram a conta. Cada página tem uma versão em Markdown: " +
      `troca a barra do fim por .md, como em ${raiz}imposto/iuc.md. A do início é ${raiz}index.md.\n\n` +
      "## Quando usar\n\n" +
      "Serve para saber quanto se paga de cada imposto em Portugal, para onde vai o dinheiro e em que lei está. " +
      "O simulador faz a conta de um salário por conta de outrem no continente, para uma pessoa solteira e sem dependentes: " +
      "o IRS é o que se apura na declaração anual, não o que se desconta em cada mês. Não faz a conta de casais, " +
      "recibos verdes, pensões ou empresas.\n\n" +
      `## Impostos\n\n${fichas.map(linha).join("\n")}\n\n## Outras páginas\n\n${outras.map(linha).join("\n")}\n`,
  );
  // Os testes correm na build sem endereço, onde não há llms.txt: confere-se aqui.
  const indice = readFileSync(join(dist, "llms.txt"), "utf-8");
  const alvos = [...indice.matchAll(/\]\((.*?)\)/g)].map((m) => m[1]);
  const partidas = alvos.filter(
    (u) => !u.startsWith(raiz) || !existsSync(join(dist, u.slice(raiz.length))),
  );
  if (partidas.length || alvos.length !== paginas.length) {
    console.error(`llms.txt: ${alvos.length} ligações para ${paginas.length} páginas; partidas: ${partidas}`);
    process.exit(1);
  }
}
console.log(`OK ${paginas.length} páginas em Markdown${urlSite ? " + llms.txt" : ""}`);
