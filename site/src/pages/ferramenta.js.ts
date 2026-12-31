// O simulador para um assistente que esteja na página inicial: só o carrega o navegador
// que tem WebMCP. A conta, os dados e a ferramenta são os do /simulador/.
import { contaCodigo, dados, ferramentaCodigo } from "../lib/conta-browser";

const pagina = `${import.meta.env.BASE_URL}simulador/`;

export const GET = () =>
  new Response(
    `${contaCodigo}\n${ferramentaCodigo}\n` +
      `const pagina = new URL(${JSON.stringify(pagina)}, location.origin).href;\n` +
      `export const { ferramenta } = criaFerramenta(constroi(${JSON.stringify(dados)}), pagina);\n`,
    { headers: { "Content-Type": "text/javascript; charset=utf-8" } },
  );
