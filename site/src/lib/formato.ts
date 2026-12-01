// O valor como a norma portuguesa escreve: vírgula decimal e espaço de
// milhar não quebrável — o valor não se parte entre linhas nem deixa o
// € órfão.
const milhar = /\B(?=(\d{3})+(?!\d))/g;

export function mostraValor(valor: number): string {
  const [, inteiro, decimais] = valor.toFixed(2).match(/^(-?\d+)(?:\.(\d+))?$/)!;
  return inteiro.replace(milhar, "\u00a0") + "," + decimais;
}

// Liga as posições em que a prosa se pode partir — o milhar e antes do
// € ou do % — com NBSP. As citações ficam de fora: o texto é o literal
// da fonte.
export function ligaTexto(texto: string): string {
  return texto.replace(/(\d)[ \t\n\r\f\v]+(?=\d{3}(?!\d)|[€%])/g, "$1\u00a0");
}
