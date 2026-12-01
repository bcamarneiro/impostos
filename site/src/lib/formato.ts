// O valor como a norma portuguesa escreve: vírgula decimal e espaço de
// milhar não quebrável — o valor não se parte entre linhas nem deixa o
// € órfão.
const milhar = /\B(?=(\d{3})+(?!\d))/g;

export function mostraValor(valor: number): string {
  // Inteiros sem casas; decimais com as casas do JSON e pelo menos duas
  // (0,189 fica 0,189; 31,7 fica 31,70). Nunca arredonda.
  const [inteiro, decimais] = String(valor).split(".");
  const parte = inteiro.replace(milhar, "\u00a0");
  return decimais === undefined ? parte : `${parte},${decimais.padEnd(2, "0")}`;
}

// Liga as posições em que a prosa se pode partir — o milhar e antes do
// € ou do % — com NBSP. As citações ficam de fora: o texto é o literal
// da fonte.
export function ligaTexto(texto: string): string {
  return texto.replace(/(\d)[ \t\n\r\f\v]+(?=\d{3}(?!\d)|[€%])/g, "$1\u00a0");
}
