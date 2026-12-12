// Espelho de ferramentas/simula.py: a conta do salário (parte 1) e do gasto (parte 2),
// com as mesmas constantes (cada uma cita o id da fonte) e a mesma ordem de contas.
// Sem bibliotecas externas: a aritmética é decimal exacta em BigInt — cada valor é um
// inteiro multiplicado por 10^CASAS. As divisões e multiplicações arredondam ao meio-par
// (o contexto do Decimal do Python) e a quantização final usa meio para cima
// (ROUND_HALF_UP), igual ao Python; os montantes saem como texto com as casas fixas.
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const CASAS = 40n; // casas decimais internas (bem acima das 28 cifras do Decimal)
const POT = 10n ** CASAS;
const MESES = 14n;
const CEM = 100n * POT; // o 100 das percentagens, na escala
const MIL = 1000n * POT; // o 1000 do ISP, na escala

// Divide num/den arredondando ao meio-par (empate vai para a cifra par).
function meioPar(num: bigint, den: bigint): bigint {
  if (den === 0n) throw new Error("divisão por zero");
  const negativo = num < 0n !== den < 0n;
  const n = num < 0n ? -num : num;
  const d = den < 0n ? -den : den;
  let q = n / d;
  const resto = (n % d) * 2n;
  if (resto > d || (resto === d && q % 2n === 1n)) q += 1n;
  return negativo ? -q : q;
}

// Produto de dois valores na escala: volta à escala com meio-par (como o Decimal).
function mult(a: bigint, b: bigint): bigint {
  return meioPar(a * b, POT);
}

// Divisão de dois valores na escala com meio-par (como o Decimal); o resultado
// volta à escala. Denominadores inteiros entram na escala (CEM, MIL).
function div(a: bigint, b: bigint): bigint {
  return meioPar(a * POT, b);
}

// max entre dois valores na escala.
function maxDec(a: bigint, b: bigint): bigint {
  return a > b ? a : b;
}

// Arredonda a `casas` casas com meio para cima, longe do zero (ROUND_HALF_UP);
// o valor fica na escala interna, com zeros a mais (como o Decimal quantizado).
function quantiza(a: bigint, casas: number): bigint {
  const fator = 10n ** (CASAS - BigInt(casas));
  const negativo = a < 0n;
  const q = negativo ? -a : a;
  const arredondado = (q + fator / 2n) / fator;
  return negativo ? -arredondado * fator : arredondado * fator;
}

// Lê um decimal em texto ("1416.80") para a escala interna. As fontes têm no
// máximo 6 casas, sempre em notação simples.
function deTexto(texto: string): bigint {
  let s = texto.trim();
  const negativo = s.startsWith("-");
  if (s.startsWith("-") || s.startsWith("+")) s = s.slice(1);
  const [inteira, decimal = ""] = s.split(".");
  if (decimal.length > Number(CASAS)) throw new Error(`demasiadas casas em «${texto}»`);
  const alinhado = decimal.padEnd(Number(CASAS), "0");
  const v = BigInt((inteira === "" ? "0" : inteira) + alinhado);
  return negativo ? -v : v;
}

// Escreve um valor na escala interna com `casas` casas fixas ("1416.80").
function paraTexto(a: bigint, casas: number): string {
  const negativo = a < 0n;
  const n = negativo ? -a : a;
  const inteira = n / POT;
  const frac = String((n % POT) / 10n ** (CASAS - BigInt(casas))).padStart(casas, "0");
  return (negativo ? "-" : "") + inteira.toString() + "." + frac;
}

// Montante ao cêntimo, em texto (o cents() do Python).
function centimo(a: bigint): string {
  return paraTexto(quantiza(a, 2), 2);
}

// Forma de um ficheiro de conteudo/fontes/ (a lista `numeros`).
type FicheiroFontes = { numeros: { id: string; valor: number }[] };

// Os seis ficheiros que o Python lê em tempo de importação.
export type DadosFontes = {
  "sim-rendimento-quintil": FicheiroFontes;
  "sim-despesa-ine": FicheiroFontes;
  "sim-iva-categorias": FicheiroFontes;
  "sim-referencias": FicheiroFontes;
  "sim-combustiveis-preco": FicheiroFontes;
  combustiveis: FicheiroFontes;
};

export type ResultadoSalario = {
  bruto: string;
  ss_trabalhador: string;
  ss_patrao: string;
  deducao: string;
  coletavel: string;
  irs: string;
  liquido: string;
};

export type Resultado = ResultadoSalario & {
  quintil: number;
  despesa_quintil: string;
  poupanca: string;
  gasto: string;
  iva: string;
  isp: string;
  imi: string;
  iuc: string;
};

// Parte 1 e parte 2 sobre uns dados dados: o espelho do módulo Python, sem leitura de ficheiros.
export function constroi(dados: DadosFontes) {
  const le = (ficheiro: keyof DadosFontes): Record<string, bigint> => {
    const mapa: Record<string, bigint> = {};
    for (const n of dados[ficheiro].numeros) mapa[n.id] = deTexto(String(n.valor));
    return mapa;
  };
  const puxa = (mapa: Record<string, bigint>, id: string): bigint => {
    const v = mapa[id];
    if (v === undefined) throw new Error(`falta «${id}» nas fontes`);
    return v;
  };

  // sim-irs-deducao-especifica
  const DEDUCAO_ESPECIFICA = deTexto("4587.09");
  // sim-irs-limiar-duas-partes
  const LIMIAR_DUAS_PARTES = deTexto("8059");
  // sim-irs-ias
  const IAS = deTexto("537.13");
  // sim-irs-minimo-12880, sim-irs-minimo-referencia e sim-irs-ias: art. 70.º n.º 1,
  // o maior entre 12 880 € e 1,5 × 14 × IAS
  const MINIMO_EXISTENCIA = maxDec(deTexto("12880"), mult(mult(deTexto("1.5"), deTexto("14")), IAS));
  // sim-irs-minimo-abatimento-declive: art. 70.º n.º 2, alínea b) — o abatimento desce
  // 2,60 € por cada € de bruto acima do referencial
  const DECLIVE_ABATIMENTO = deTexto("2.60");
  // sim-irs-minimo-abatimento-parcela-final: art. 70.º n.º 2, alínea b) — parcela fixa
  // «Limite despesas gerais ÷ taxa do 1.º escalão» (250 ÷ 0,122 = 2 049,18 €)
  const PARCELA_LIMITE = deTexto("2049.18");
  // sim-irs-minimo-abatimento-alinea-c: art. 70.º, n.º 3, L = 14 628,01 €; acima de L,
  // art. 70.º n.º 2, alínea c), o abatimento desce 1,35 € por cada € de bruto
  // (sim-irs-minimo-abatimento-declive-alinea-c)
  const LIMITE_ALINEA_C = deTexto("14628.01");
  const DECLIVE_ALINEA_C = deTexto("1.35");
  // sim-irs-escalao-1-limite: limite do 1.º escalão, parcela da alínea c)
  const LIMITE_ESCALAO_1 = deTexto("8342");
  // sim-irs-despesas-gerais-tecto: art. 78.º-B n.º 1, tecto anual por titular
  const DEDUCAO_COLETA = deTexto("250");

  // sim-irs-escalao-k-limite (k = 1…8)
  const LIMITES = ["8342", "12587", "17838", "23089", "29397", "43090", "46566", "86634"].map(deTexto);
  // sim-irs-escalao-k-taxa-media (k = 1…8)
  const TAXA_MEDIA = ["12.2", "13.212", "15.416", "17.277", "20.136", "24.732", "26.103", "34.658"].map(deTexto);
  // sim-irs-escalao-k-taxa (k = 1…9)
  const TAXA_NORMAL = ["12.2", "15.2", "20.7", "23.6", "30.6", "34.6", "43.1", "44.6", "48.0"].map(deTexto);

  // Contribuições da Segurança Social (Código Contributivo; sem fonte no ficheiro de IRS)
  const TAXA_SS_TRABALHADOR = deTexto("11");
  const TAXA_SS_PATRAO = deTexto("23.75");

  // IRS anual de uma coletável: regra das duas partes (CIRS art. 68.º).
  const irsDaColetavel = (coletavel: bigint): bigint => {
    if (coletavel <= 0n) return 0n;
    if (coletavel <= LIMIAR_DUAS_PARTES) return div(mult(coletavel, TAXA_MEDIA[0]), CEM);
    const k = LIMITES.findIndex((limite) => coletavel <= limite);
    const i = k === -1 ? LIMITES.length : k;
    if (i === 0) return div(mult(coletavel, TAXA_MEDIA[0]), CEM);
    // até ao limite do escalão anterior à taxa média dele; o resto à taxa normal deste
    return div(
      mult(LIMITES[i - 1], TAXA_MEDIA[i - 1]) + mult(coletavel - LIMITES[i - 1], TAXA_NORMAL[i]),
      CEM,
    );
  };

  // Devolve o ano de um salário bruto mensal (texto ou número): bruto, SS, dedução,
  // coletável, IRS a pagar e líquido.
  const calculaSalario = (salarioMensal: number | string): ResultadoSalario => {
    const mensal = deTexto(String(salarioMensal));
    const bruto = mensal * MESES;
    const ssTrabalhador = div(mult(bruto, TAXA_SS_TRABALHADOR), CEM);
    const ssPatrao = div(mult(bruto, TAXA_SS_PATRAO), CEM);
    const deducao = maxDec(DEDUCAO_ESPECIFICA, ssTrabalhador);
    const coletavel = bruto - deducao;
    let irs: bigint;
    if (bruto <= MINIMO_EXISTENCIA) {
      irs = 0n;
    } else {
      // art. 70.º n.º 2, alínea b): o abatimento à coletável é a diferença positiva entre o
      // referencial menos 2,60 € por cada € de bruto acima dele, menos a parcela final
      // (2 049,18 €) e a soma das deduções específicas.
      let abatimento: bigint;
      if (bruto <= LIMITE_ALINEA_C) {
        abatimento = maxDec(
          0n,
          MINIMO_EXISTENCIA - mult(DECLIVE_ABATIMENTO, bruto - MINIMO_EXISTENCIA) - PARCELA_LIMITE - deducao,
        );
      } else {
        // art. 70.º n.º 2, alínea c): acima de L (n.º 3), o abatimento desce 1,35 € por cada
        // € de bruto acima de L, a partir de L − limite do 1.º escalão
        abatimento = maxDec(
          0n,
          LIMITE_ALINEA_C - LIMITE_ESCALAO_1 - mult(DECLIVE_ALINEA_C, bruto - LIMITE_ALINEA_C) - deducao,
        );
      }
      // art. 78.º-B n.º 1: da coleta deduz-se o tecto anual das despesas gerais familiares;
      // a dedução não gera reembolso (IRS nunca negativo).
      irs = maxDec(0n, irsDaColetavel(coletavel - abatimento) - DEDUCAO_COLETA);
    }
    const liquido = bruto - ssTrabalhador - irs;
    return {
      bruto: centimo(bruto),
      ss_trabalhador: centimo(ssTrabalhador),
      ss_patrao: centimo(ssPatrao),
      deducao: centimo(deducao),
      coletavel: centimo(coletavel),
      irs: centimo(irs),
      liquido: centimo(liquido),
    };
  };

  // --- parte 2: o lado do gasto ---

  const _quintil = le("sim-rendimento-quintil");
  const _despesa = le("sim-despesa-ine");
  const _iva = le("sim-iva-categorias");
  const _ref = le("sim-referencias");
  const _combPreco = le("sim-combustiveis-preco");
  const _combustiveis = le("combustiveis");

  // Pressuposto: a pessoa é um agregado de uma pessoa (adulto equivalente = 1).
  // Os cortes são de rendimento líquido por adulto equivalente (ICOR 2025, rendimentos de
  // 2024, sim-rendimento-quintil.json); a despesa média por quintil vem do IDF 2022/23
  // (sim-despesa-ine.json) — bases diferentes, e a despesa não está actualizada para 2026.
  const CORTES_QUINTIL = [
    puxa(_quintil, "rendimento-q1-q2"),
    puxa(_quintil, "rendimento-q2-q3"),
    puxa(_quintil, "rendimento-q3-q4"),
    puxa(_quintil, "rendimento-q4-q5"),
  ];
  const DESPESA_QUINTIL = [1, 2, 3, 4, 5].map((k) => puxa(_despesa, "despesa-q" + k));
  const CATEGORIAS = Array.from({ length: 13 }, (_, i) => String(i + 1).padStart(2, "0"));

  // 1 a 5 pelos cortes P20…P80 (sim-rendimento-quintil); ≤ corte entra no quintil.
  const quintilDe = (liquidoAnual: bigint): number => {
    for (let i = 0; i < CORTES_QUINTIL.length; i++) {
      if (liquidoAnual <= CORTES_QUINTIL[i]) return i + 1;
    }
    return 5;
  };

  // Pesos de uma categoria nos cinco quintis, ancorados no 3.º (sim-despesa-ine).
  const pesosDe = (cat: string): bigint[] => {
    const p3 = puxa(_despesa, "estrutura-" + cat);
    const p2 = p3 - puxa(_despesa, "trans-" + cat + "-q2-q3");
    const p1 = p2 - puxa(_despesa, "trans-" + cat + "-q1-q2");
    const p4 = p3 + puxa(_despesa, "trans-" + cat + "-q3-q4");
    const p5 = p4 + puxa(_despesa, "trans-" + cat + "-q4-q5");
    return [p1, p2, p3, p4, p5].map((p) => maxDec(0n, p));
  };

  const _pesos: Record<string, bigint[]> = {};
  for (const cat of CATEGORIAS) _pesos[cat] = pesosDe(cat);

  // Pesos das 13 categorias no quintil q (0 a 4), normalizados para somar 100.
  const pesosQuintil = (q: number): bigint[] => {
    const bruto = CATEGORIAS.map((cat) => _pesos[cat][q]);
    const soma = bruto.reduce((a, p) => a + p, 0n);
    return bruto.map((p) => div(p * 100n, soma));
  };

  // Parte 1 mais o lado do gasto: quintil, poupança, gasto, IVA e, com os interruptores,
  // ISP, IMI e IUC.
  const calcula = (
    salarioMensal: number | string,
    tenhoCarro = false,
    tenhoCasa = false,
  ): Resultado => {
    const r = calculaSalario(salarioMensal);
    const liquido = deTexto(r.liquido);
    const quintil = quintilDe(liquido);
    // poupança = max(0, 1 − despesa do quintil ÷ líquido), razão 0–1 com 4 casas.
    // Sem líquido positivo a poupança não se define: fica 0.
    let poupanca: bigint;
    if (liquido <= 0n) {
      poupanca = 0n;
    } else {
      poupanca = quantiza(maxDec(0n, POT - div(DESPESA_QUINTIL[quintil - 1], liquido)), 4);
    }
    const gasto = mult(liquido, POT - poupanca);
    // O gasto já traz o IVA embutido nos preços; o valor tributável exclui o próprio imposto
    // (CIVA art. 16.º): extrai-se do preço final, base × taxa/(100+taxa).
    let iva = 0n;
    const pesos = pesosQuintil(quintil - 1);
    CATEGORIAS.forEach((cat, i) => {
      const taxa = puxa(_iva, "iva-cat-" + cat);
      iva += mult(mult(gasto, div(pesos[i], CEM)), div(taxa, 100n * POT + taxa));
    });
    // ISP: litros = gasto anual em combustível ÷ preço da gasolina 95; × (taxa + adicionamento
    // de CO2, que se paga à parte da taxa — CIEC art. 92.º-A) por 1 000 l
    const litros = div(puxa(_ref, "despesa-combustivel-072"), puxa(_combPreco, "preco-gasolina-95"));
    const isp = tenhoCarro
      ? div(
          mult(litros, puxa(_combustiveis, "isp-gasolina-sem-chumbo") + puxa(_combustiveis, "co2-gasolina")),
          MIL,
        )
      : 0n;
    const imi = tenhoCasa ? puxa(_ref, "imi-medio-predio-urbano") : 0n;
    // IUC: carro de exemplo da ficha impostos/iuc.json (1 200 cm³, 120 g/km NEDC, 2020,
    // coeficiente 1,15). No Python sem carro é D(0), que se escreve «0»; aqui «0.00» como
    // os restantes montantes.
    const iuc = tenhoCarro ? deTexto("111.46") : 0n;
    return {
      ...r,
      quintil,
      despesa_quintil: centimo(DESPESA_QUINTIL[quintil - 1]),
      poupanca: liquido <= 0n ? "0" : paraTexto(poupanca, 4),
      gasto: centimo(gasto),
      iva: centimo(iva),
      isp: centimo(isp),
      imi: centimo(imi),
      iuc: centimo(iuc),
    };
  };

  // Salário mensal abaixo do qual o simulador não simula (o mínimo de existência ÷ 14).
  return { irsDaColetavel, calculaSalario, calcula, salarioMinimo: centimo(div(MINIMO_EXISTENCIA, MESES * POT)) };
}

// Leitura por omissão, igual à do Python: sobe pastas até encontrar conteudo/fontes/
// e lê os seis ficheiros em tempo de importação.
const NOMES_FONTES = [
  "sim-rendimento-quintil",
  "sim-despesa-ine",
  "sim-iva-categorias",
  "sim-referencias",
  "sim-combustiveis-preco",
  "combustiveis",
] as const;

function lerFontes(): DadosFontes {
  let pasta = dirname(fileURLToPath(import.meta.url));
  for (let subida = 0; subida < 12; subida++) {
    const fontes = join(pasta, "conteudo", "fontes");
    if (existsSync(fontes)) {
      const dados = {} as DadosFontes;
      for (const nome of NOMES_FONTES) {
        dados[nome] = JSON.parse(readFileSync(join(fontes, nome + ".json"), "utf-8")) as FicheiroFontes;
      }
      return dados;
    }
    const acima = dirname(pasta);
    if (acima === pasta) break;
    pasta = acima;
  }
  throw new Error("conteudo/fontes/ não encontrado a partir de " + import.meta.url);
}

const POR_OMISSAO = constroi(lerFontes());

export const irsDaColetavel = POR_OMISSAO.irsDaColetavel;
export const calculaSalario = POR_OMISSAO.calculaSalario;
export const calcula = POR_OMISSAO.calcula;


