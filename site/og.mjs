// As imagens de partilha (og:image, 1200×630), uma por página, no fim da
// build (npm run build: astro build && node seo.mjs && node og.mjs). Cada
// HTML do dist diz o seu og:title e o caminho do seu og:image (o Base.astro
// escreve-os); aqui pinta-se um SVG com o logótipo (o mesmo desenho do
// favicon.svg) e o título, e o sharp — SVG→PNG local, sem serviços
// externos — passa-o a PNG em public/imagens/og/<id>.png e no dist.
// Só reescreve o PNG da public/ quando muda: assim a public/ não parece
// mais nova que o dist a cada build.
import { readFileSync, readdirSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const aqui = dirname(fileURLToPath(import.meta.url));
const dist = join(aqui, "dist");
const pastaPublica = join(aqui, "public", "imagens", "og");
const pastaDist = join(dist, "imagens", "og");

// O desenho do logótipo: os <path> do favicon.svg (viewBox 0 0 32 32).
const logotipo = readFileSync(join(aqui, "public", "favicon.svg"), "utf-8")
  .match(/<path[^>]*\/>/g)
  .join("\n");

function lista(dir) {
  const ficheiros = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) ficheiros.push(...lista(p));
    else if (e.name.endsWith(".html")) ficheiros.push(p);
  }
  return ficheiros.sort();
}

const desfaz = (t) =>
  t.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">").replace(/&amp;/g, "&");
const escapa = (t) =>
  t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function meta(html, propriedade) {
  const m = html.match(new RegExp(`<meta property="${propriedade}" content="([^"]*)"`));
  return m ? desfaz(m[1]) : null;
}

// Parte o título em linhas de até `largura` caracteres, por palavras.
function linhas(texto, largura) {
  const saida = [];
  let linha = "";
  for (const palavra of texto.split(/\s+/)) {
    if (linha && (linha + " " + palavra).length > largura) {
      saida.push(linha);
      linha = palavra;
    } else linha = linha ? `${linha} ${palavra}` : palavra;
  }
  if (linha) saida.push(linha);
  return saida;
}

// O cartão: a bancada (--balcao do tema claro), um papel branco, o
// logótipo e o nome em cima, o título da página em grande.
function cartao(titulo, nome) {
  let tamanho = 76;
  let partes = linhas(titulo, 19);
  if (partes.length > 4) {
    tamanho = 58;
    partes = linhas(titulo, 25);
  }
  partes = partes.slice(0, 5);
  const texto = partes
    .map((l, i) => `<text x="120" y="${300 + i * tamanho * 1.15}">${escapa(l)}</text>`)
    .join("\n");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<rect width="1200" height="630" fill="#e3e7eb"/>
<rect x="60" y="50" width="1080" height="530" rx="18" fill="#ffffff" stroke="#c9d0d7" stroke-width="2"/>
<g transform="translate(110 80) scale(4.2)">${logotipo}</g>
<text x="260" y="182" font-family="DejaVu Sans, sans-serif" font-size="40" font-weight="bold" fill="#1b2430">${escapa(nome)}</text>
<g font-family="DejaVu Sans, sans-serif" font-size="${tamanho}" font-weight="bold" fill="#1b2430">
${texto}
</g>
<path d="M120 540h300" stroke="#ffe14d" stroke-width="14" stroke-linecap="round"/>
</svg>`;
}

mkdirSync(pastaPublica, { recursive: true });
mkdirSync(pastaDist, { recursive: true });
let feitas = 0;
for (const ficheiro of lista(dist)) {
  const html = readFileSync(ficheiro, "utf-8");
  const tituloCompleto = meta(html, "og:title");
  const imagem = meta(html, "og:image");
  if (!tituloCompleto || !imagem) {
    console.error(`${ficheiro}: falta og:title ou og:image`);
    process.exit(1);
  }
  const id = imagem.match(/\/imagens\/og\/([^/]+)\.png$/)[1];
  // «<página> · <NOME>» → o título e o nome; no início, o título é o NOME e a frase.
  const [titulo, nome] = tituloCompleto.includes(" · ")
    ? tituloCompleto.split(" · ")
    : [tituloCompleto.replace(/^[^—]*—\s*/, ""), tituloCompleto.split(" — ")[0]];
  const png = await sharp(Buffer.from(cartao(titulo.charAt(0).toUpperCase() + titulo.slice(1), nome))).png().toBuffer();
  const publico = join(pastaPublica, `${id}.png`);
  if (!existsSync(publico) || !readFileSync(publico).equals(png)) writeFileSync(publico, png);
  writeFileSync(join(pastaDist, `${id}.png`), png);
  feitas++;
}
console.log(`OK ${feitas} imagens og (1200×630) em public/imagens/og/`);
