// O que o browser precisa para fazer a conta, preparado em build: os dados das fontes e o
// constroi() do simula.ts. Serve o /simulador/ e o /ferramenta.js.
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { transformWithOxc } from "vite";

let raiz = process.cwd();
while (!existsSync(join(raiz, "conteudo", "fontes", "sim-iva-categorias.json"))) {
  const acima = dirname(raiz);
  if (acima === raiz) throw new Error("conteudo/fontes/ não encontrado a partir da conta.");
  raiz = acima;
}

// Os seis ficheiros que o constroi(dados) do simula.ts lê (só id e valor — o resto da
// ficha fica nas páginas das fontes).
const NOMES = [
  "sim-rendimento-quintil",
  "sim-despesa-ine",
  "sim-iva-categorias",
  "sim-referencias",
  "sim-combustiveis-preco",
  "combustiveis",
];
export const dados = Object.fromEntries(
  NOMES.map((nome) => {
    const { numeros } = JSON.parse(readFileSync(join(raiz, "conteudo", "fontes", nome + ".json"), "utf-8"));
    return [nome, { numeros: numeros.map(({ id, valor }: { id: string; valor: number }) => ({ id, valor })) }];
  }),
);

// A mesma fonte da lib, sem a leitura por omissão (é de node) e sem imports nem exports:
// não há uma segunda versão da conta.
const paraBrowser = async (nome: string) => {
  const fonte = readFileSync(join(process.cwd(), "src", "lib", nome), "utf-8")
    .split("// Leitura por omissão")[0]
    .replace(/^import .*$/gm, "")
    .replace(/^export /gm, "");
  return (await transformWithOxc(fonte, nome, { lang: "ts" })).code;
};
export const contaCodigo = await paraBrowser("simula.ts");
export const ferramentaCodigo = await paraBrowser("ferramenta.ts");
