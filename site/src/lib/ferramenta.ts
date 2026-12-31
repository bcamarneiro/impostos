// A conta do simulador como a página a mostra e como um assistente a pede (WebMCP,
// webmachinelearning.github.io/webmcp, ainda em rascunho). Só lê, não conta visitas nem
// envia nada. Sem imports: o conta-browser.ts também o crava em /ferramenta.js.

// O valor como a norma portuguesa escreve, a partir dos cêntimos.
export const euros = (centimos: number) => {
  const absoluto = String(Math.abs(Math.round(centimos)));
  const inteiro = (absoluto.slice(0, -2) || "0").replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0");
  return inteiro + "," + absoluto.padStart(3, "0").slice(-2) + "\u00a0€";
};
// O calcula devolve euros em texto («491.90»); o euros() quer cêntimos.
export const aoCentimo = (valor: string | number) => Math.round(Number(valor) * 100);

export function criaFerramenta(conta: any, pagina: string) {
  // Porque não se faz a conta deste salário; null se se faz.
  const recusa = (n: number) => {
    if (Number.isFinite(n) && n > 100000) return "Acima de 100 000 € não simulamos.";
    if (Number.isFinite(n) && n >= 0 && n < Number(conta.salarioMinimo))
      return `Abaixo de ${euros(aoCentimo(conta.salarioMinimo))} não simulamos.`;
    // Mais do que cêntimos também não: o campo só aceita duas casas.
    if (!Number.isFinite(n) || n < 0 || Number(n.toFixed(2)) !== n)
      return "Escreve o teu salário bruto mensal, por exemplo 1 200.";
    return null;
  };

  // O ano de um salário, em cêntimos: é daqui que saem a página e a ferramenta dos agentes.
  const fazConta = (n: number, carro: boolean, casa: boolean) => {
    const r = conta.calcula(n, carro, casa);
    // A barra parte o custo do trabalho (bruto + SS do patrão): o que sobra
    // para ti já sem o IVA, o ISP, o IMI e o IUC, e cada imposto.
    const custo = aoCentimo(r.bruto) + aoCentimo(r.ss_patrao);
    const valor: Record<string, number> = {
      "irs": aoCentimo(r.irs),
      "ss-tua": aoCentimo(r.ss_trabalhador),
      "ss-patrao": aoCentimo(r.ss_patrao),
      "iva": aoCentimo(r.iva),
      "isp": aoCentimo(r.isp),
      "imi": aoCentimo(r.imi),
      "iuc": aoCentimo(r.iuc),
    };
    valor.fica = custo - Object.values(valor).reduce((a, v) => a + v, 0);
    const impostos = custo - valor.fica;
    const por100 = custo > 0 ? Math.round((impostos / custo) * 1000) / 10 : 0;
    return { r, custo, valor, impostos, por100 };
  };

  const emEuros = (centimos: number) => centimos / 100;
  const ferramenta = {
    name: "simula_impostos_do_salario",
    description:
      "Calcula quanto se paga de impostos num ano em Portugal com um salário bruto mensal: IRS, Segurança Social, IVA e, " +
      "se houver carro ou casa, ISP, IUC e IMI. Só para solteiro, sem dependentes, por conta de outrem, no continente, " +
      "com 14 meses de salário. O IRS é o da declaração anual, não o desconto mensal. É uma estimativa.",
    inputSchema: {
      type: "object",
      required: ["salario_bruto_mensal"],
      properties: {
        salario_bruto_mensal: {
          type: "number", minimum: Number(conta.salarioMinimo), maximum: 100000,
          description: "Salário bruto por mês, em euros, com duas casas no máximo",
        },
        tem_carro: { type: "boolean", description: "Junta o ISP e o IUC de um carro de exemplo a gasolina (por omissão, não)" },
        tem_casa: { type: "boolean", description: "Junta o IMI médio de um prédio urbano (por omissão, não)" },
      },
    },
    annotations: { readOnlyHint: true },
    execute: async ({ salario_bruto_mensal: n, tem_carro = false, tem_casa = false }: any = {}) => {
      const porque = typeof n === "number" ? recusa(n) : recusa(NaN);
      if (porque) return { erro: porque };
      const { r, custo, valor, impostos, por100 } = fazConta(n, tem_carro === true, tem_casa === true);
      return {
        euros_por_ano: {
          custo_do_trabalho: emEuros(custo),
          salario_bruto: Number(r.bruto),
          irs: emEuros(valor.irs),
          seguranca_social_do_trabalhador: emEuros(valor["ss-tua"]),
          seguranca_social_do_patrao: emEuros(valor["ss-patrao"]),
          salario_liquido: Number(r.liquido),
          iva_do_que_gasta: emEuros(valor.iva),
          isp: emEuros(valor.isp),
          iuc: emEuros(valor.iuc),
          imi: emEuros(valor.imi),
          total_de_impostos: emEuros(impostos),
          fica_depois_de_todos: emEuros(valor.fica),
        },
        impostos_em_cada_100_euros_de_custo: por100,
        pressupostos:
          "Solteiro, sem dependentes, por conta de outrem, no continente, 14 meses. O IVA é estimado pela despesa média do INE; " +
          "o carro e a casa são de exemplo. As fontes estão na página.",
        pagina,
      };
    },
  };
  return { recusa, fazConta, ferramenta };
}
