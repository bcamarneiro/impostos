// O fim da build (npm run build: astro build && node seo.mjs). Gera o
// apple-touch-icon.png a partir do mesmo SVG do favicon (o playwright
// que já está nas devDependencies pinta-o aos 180×180 dos iPhones, sem
// serviços externos) e escreve o robots.txt — e o sitemap.xml, só quando
// o URL_SITE (site/src/nome.ts, lido de variável de ambiente) existe, com
// o BASE_PATH e a barra final, como o Astro (trailingSlash: "always").
// Enquanto vazio — o domínio ainda não existe (hal-iqdc) — o robots.txt
// proíb tudo: o site fica privado e nada se indexa antes de tempo.
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join, relative, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const aqui = dirname(fileURLToPath(import.meta.url));
const dist = join(aqui, "dist");
const urlSite = (process.env.URL_SITE ?? "").replace(/\/+$/, "");
// BASE_PATH: "" ou "/impostos" (sem barra no fim), como no astro.config.
const base = (process.env.BASE_PATH ?? "").replace(/^\/+|\/+$/g, "");
const prefixo = base ? `/${base}` : "";

// — apple-touch-icon.png: o favicon.svg aos 180×180, pousado na bancada
// (--balcao do tema claro), com uma folga à volta como um ícone de app.
const svg = readFileSync(join(aqui, "public", "favicon.svg"), "utf-8").replace(
  'width="32" height="32"',
  'width="172" height="172"',
);
const browser = await chromium.launch({ channel: "chromium" });
const page = await browser.newPage({ viewport: { width: 180, height: 180 } });
await page.setContent(
  `<!doctype html><body style="margin:0;width:180px;height:180px;display:grid;place-items:center;background:#e3e7eb">${svg}</body>`,
);
await page.screenshot({ path: join(dist, "apple-touch-icon.png") });
await browser.close();

// — robots.txt e sitemap.xml: as rotas saem das páginas do dist, como no
// captura.mjs (dist/imposto/iva/index.html → /imposto/iva/).
function lista(dir) {
  const ficheiros = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) ficheiros.push(...lista(p));
    else if (e.name === "index.html") ficheiros.push(p);
  }
  return ficheiros.sort();
}
const rotas = lista(dist).map((ficheiro) => {
  const r = relative(dist, ficheiro).replace(/(^|\/)index\.html$/, "");
  return r ? "/" + r : "/";
});

if (!urlSite) {
  writeFileSync(join(dist, "robots.txt"), "User-agent: *\nDisallow: /\n");
  console.log("OK apple-touch-icon.png + robots.txt (privado: Disallow: /)");
} else {
  // Os testes correm na build sem endereço, onde não há JSON-LD: confere-se aqui.
  for (const ficheiro of lista(dist)) {
    const rota = "/" + relative(dist, ficheiro).replace(/index\.html$/, "");
    const tipo = rota === "/" ? "WebSite" : rota.startsWith("/imposto/") ? "BreadcrumbList" : null;
    const achados = [...readFileSync(ficheiro, "utf-8").matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/gs)]
      .map((m) => JSON.parse(m[1]));
    if (rota === "/" && !achados[0]?.author?.sameAs?.length) {
      console.error("/: o JSON-LD não diz quem é o autor (author.sameAs)");
      process.exit(1);
    }
    const tipos = achados.map((a) => a["@type"]).join();
    if (tipos !== (tipo ?? "")) {
      console.error(`${rota}: JSON-LD «${tipos}», esperava «${tipo ?? "nenhum"}»`);
      process.exit(1);
    }
  }
  // Content-Signal (contentsignals.org): sim a aparecer em pesquisas e a ser lido para
  // responder a perguntas. Do treino de modelos (ai-train) não se diz nada.
  writeFileSync(
    join(dist, "robots.txt"),
    `User-agent: *\nContent-Signal: search=yes, ai-input=yes\nAllow: /\nSitemap: ${urlSite}${prefixo}/sitemap.xml\n`,
  );
  writeFileSync(
    join(dist, "sitemap.xml"),
    `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n` +
      rotas.map((rota) => `  <url><loc>${urlSite}${prefixo}${rota === "/" ? "/" : `${rota}/`}</loc></url>`).join("\n") +
      "\n</urlset>\n",
  );
  console.log(
    `OK apple-touch-icon.png + robots.txt (público: ${urlSite}), sitemap.xml com ${rotas.length} páginas`,
  );
}
