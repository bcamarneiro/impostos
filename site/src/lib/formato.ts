// O formato português dos valores: milhar com espaço, vírgula decimal
// e, nos decimais, pelo menos duas casas (as extra ficam como no JSON).
export function mostraValor(valor: number): string {
  const bruto = String(valor);
  if (Number.isInteger(valor)) {
    return bruto.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  }
  const [parte, decimais] = bruto.split(".");
  return `${parte.replace(/\B(?=(\d{3})+(?!\d))/g, " ")},${decimais.padEnd(2, "0")}`;
}
