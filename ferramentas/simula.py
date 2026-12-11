"""Simulador do salário (parte 1): uma pessoa solteira, sem dependentes, trabalho dependente, continente.

Os números vêm de conteudo/fontes/sim-irs-2026.json (cada constante cita o id da fonte).
Taxas em percentagem, como no ficheiro. Montantes em euros, ao cêntimo.
Deduções à coleta: assume o tecto legal (art. 78.º-B) — ninguém aqui conhece as tuas despesas dedutíveis.

Parte 2 (`calcula`): o lado do gasto. Quintil pelo líquido, despesa média do quintil, poupança,
IVA por categoria (sim-despesa-ine e sim-iva-categorias) e, com os interruptores, ISP, IMI e IUC.

O quintil é uma construção do simulador: os cortes são de rendimento líquido por adulto
equivalente (ICOR 2025, rendimentos de 2024, sim-rendimento-quintil.json) e a despesa média por
quintil vem do IDF 2022/23, ordenada por rendimento total equivalente (sim-despesa-ine.json) —
bases diferentes, e a despesa não está actualizada para 2026. Não é «o teu quintil» segundo
nenhuma das duas fontes sozinha; a página tem de o apresentar como pressuposto.
"""
import json
import pathlib
from decimal import Decimal as D, ROUND_HALF_UP

CENT = D("0.01")
MESES = 14

# sim-irs-deducao-especifica
DEDUCAO_ESPECIFICA = D("4587.09")
# sim-irs-limiar-duas-partes
LIMIAR_DUAS_PARTES = D("8059")
# sim-irs-ias
IAS = D("537.13")
# sim-irs-minimo-12880, sim-irs-minimo-referencia e sim-irs-ias: art. 70.º n.º 1, o maior entre 12 880 € e 1,5 × 14 × IAS
MINIMO_EXISTENCIA = max(D("12880"), D("1.5") * MESES * IAS)
# Salário mensal abaixo do qual o simulador não simula (o mínimo de existência ÷ 14).
SALARIO_MINIMO = (MINIMO_EXISTENCIA / MESES).quantize(CENT, rounding=ROUND_HALF_UP)
# sim-irs-minimo-abatimento-declive: art. 70.º n.º 2, alínea b) — acima do referencial, o abatimento
# do mínimo de existência desce 2,60 € por cada € de rendimento bruto acima do valor de referência
DECLIVE_ABATIMENTO = D("2.60")
# sim-irs-minimo-abatimento-parcela-final: art. 70.º n.º 2, alínea b) — parcela fixa «Limite despesas
# gerais ÷ taxa do 1.º escalão» (250 ÷ 0,122 = 2 049,18 €), que sai do abatimento em todos os casos
PARCELA_LIMITE = D("2049.18")
# sim-irs-minimo-abatimento-alinea-c: art. 70.º, n.º 3, L = 12 880 − 2 049,18 ÷ 3,60 + 8 342 ÷ 3,60 = 14 628,01 €;
# acima de L, art. 70.º n.º 2, alínea c), o abatimento desce 1,35 € por cada € de bruto (sim-irs-minimo-abatimento-declive-alinea-c)
LIMITE_ALINEA_C = D("14628.01")
DECLIVE_ALINEA_C = D("1.35")
# sim-irs-escalao-1-limite: limite do 1.º escalão, parcela da alínea c)
LIMITE_ESCALAO_1 = D("8342")
# sim-irs-despesas-gerais-tecto: art. 78.º-B n.º 1, tecto anual por titular da dedução à coleta
# das despesas gerais familiares
DEDUCAO_COLETA = D("250")

# sim-irs-escalao-k-limite (k = 1…8)
LIMITES = [D("8342"), D("12587"), D("17838"), D("23089"), D("29397"), D("43090"), D("46566"), D("86634")]
# sim-irs-escalao-k-taxa-media (k = 1…8)
TAXA_MEDIA = [D("12.2"), D("13.212"), D("15.416"), D("17.277"), D("20.136"), D("24.732"), D("26.103"), D("34.658")]
# sim-irs-escalao-k-taxa (k = 1…9)
TAXA_NORMAL = [D("12.2"), D("15.2"), D("20.7"), D("23.6"), D("30.6"), D("34.6"), D("43.1"), D("44.6"), D("48.0")]

# Contribuições da Segurança Social (Código Contributivo; sem fonte no ficheiro de IRS)
TAXA_SS_TRABALHADOR = D("11")
TAXA_SS_PATRAO = D("23.75")


def cents(valor):
    return valor.quantize(CENT, rounding=ROUND_HALF_UP)


def irs_da_coletavel(coletavel):
    """IRS anual de uma coletável: regra das duas partes (CIRS art. 68.º)."""
    if coletavel <= 0:
        return D("0")
    if coletavel <= LIMIAR_DUAS_PARTES:
        return coletavel * TAXA_MEDIA[0] / 100
    k = next((i for i, limite in enumerate(LIMITES) if coletavel <= limite), len(LIMITES))
    if k == 0:
        return coletavel * TAXA_MEDIA[0] / 100
    # até ao limite do escalão anterior à taxa média dele; o resto à taxa normal deste
    return (LIMITES[k - 1] * TAXA_MEDIA[k - 1] + (coletavel - LIMITES[k - 1]) * TAXA_NORMAL[k]) / 100


def calcula_salario(salario_mensal):
    """Devolve o ano de um salário bruto mensal (texto ou número): bruto, SS, dedução, coletável, IRS a pagar e líquido."""
    mensal = D(str(salario_mensal))
    bruto = mensal * MESES
    ss_trabalhador = bruto * TAXA_SS_TRABALHADOR / 100
    ss_patrao = bruto * TAXA_SS_PATRAO / 100
    deducao = max(DEDUCAO_ESPECIFICA, ss_trabalhador)
    coletavel = bruto - deducao
    if bruto <= MINIMO_EXISTENCIA:
        irs = D("0")
    else:
        # art. 70.º n.º 2, alínea b): o abatimento à coletável é a diferença positiva entre o
        # referencial menos 2,60 € por cada € de bruto acima dele, menos a parcela final (2 049,18 €)
        # e a soma das deduções específicas; o IRS incide só na parte da coletável que exceder o abatimento.
        # Mesmo no referencial, o IRS só dá zero com os 250 € de despesas gerais assumidos; sem elas
        # seria 250 € a 920 €/mês.
        if bruto <= LIMITE_ALINEA_C:
            abatimento = max(D("0"), MINIMO_EXISTENCIA - DECLIVE_ABATIMENTO * (bruto - MINIMO_EXISTENCIA)
                             - PARCELA_LIMITE - deducao)
        else:
            # art. 70.º n.º 2, alínea c): acima de L (n.º 3), o abatimento desce 1,35 € por cada € de bruto
            # acima de L, a partir de L − limite do 1.º escalão
            abatimento = max(D("0"), LIMITE_ALINEA_C - LIMITE_ESCALAO_1
                             - DECLIVE_ALINEA_C * (bruto - LIMITE_ALINEA_C) - deducao)
        # art. 78.º-B n.º 1: da coleta deduz-se o tecto anual das despesas gerais familiares; o mínimo
        # de existência (art. 70.º, n.º 2, al. b) já embute o limite das despesas gerais, e a dedução
        # à coleta só se tira fora dele. A dedução não gera reembolso (IRS nunca negativo).
        irs = max(D("0"), irs_da_coletavel(coletavel - abatimento) - DEDUCAO_COLETA)
    liquido = bruto - ss_trabalhador - irs
    return {
        "bruto": cents(bruto),
        "ss_trabalhador": cents(ss_trabalhador),
        "ss_patrao": cents(ss_patrao),
        "deducao": cents(deducao),
        "coletavel": cents(coletavel),
        "irs": cents(irs),
        "liquido": cents(liquido),
    }


# --- parte 2: o lado do gasto ---

RAIZ = pathlib.Path(__file__).resolve().parent.parent
FONTES = RAIZ / "conteudo" / "fontes"


def _numeros(nome):
    """Lê a lista `numeros` de um ficheiro de fontes: {id: Decimal}."""
    dados = json.loads((FONTES / nome).read_text(encoding="utf-8"))
    return {n["id"]: D(str(n["valor"])) for n in dados["numeros"]}


_QUINTIL = _numeros("sim-rendimento-quintil.json")
_DESPESA = _numeros("sim-despesa-ine.json")
_IVA = _numeros("sim-iva-categorias.json")
_REF = _numeros("sim-referencias.json")
_COMB_PRECO = _numeros("sim-combustiveis-preco.json")
_COMBUSTIVEIS = _numeros("combustiveis.json")

# Pressuposto: a pessoa é um agregado de uma pessoa (adulto equivalente = 1).
# O quintil é uma construção do simulador: os cortes são de rendimento líquido por adulto
# equivalente (ICOR 2025, rendimentos de 2024, sim-rendimento-quintil.json) e a despesa média por
# quintil vem do IDF 2022/23, ordenada por rendimento total equivalente (sim-despesa-ine.json) —
# bases diferentes, e a despesa não está actualizada para 2026. Não é «o teu quintil» segundo
# nenhuma das duas fontes sozinha; a página tem de o apresentar como pressuposto.
CORTES_QUINTIL = [_QUINTIL["rendimento-q1-q2"], _QUINTIL["rendimento-q2-q3"],
                  _QUINTIL["rendimento-q3-q4"], _QUINTIL["rendimento-q4-q5"]]
DESPESA_QUINTIL = [_DESPESA["despesa-q%d" % k] for k in range(1, 6)]
CATEGORIAS = ["%02d" % i for i in range(1, 14)]


def _quintil(liquido_anual):
    """1 a 5 pelos cortes P20…P80 (sim-rendimento-quintil); ≤ corte entra no quintil."""
    return next((i + 1 for i, corte in enumerate(CORTES_QUINTIL) if liquido_anual <= corte), 5)


def _pesos(cat):
    """Pesos de uma categoria nos cinco quintis, ancorados no 3.º (sim-despesa-ine)."""
    p3 = _DESPESA["estrutura-" + cat]
    p2 = p3 - _DESPESA["trans-%s-q2-q3" % cat]
    p1 = p2 - _DESPESA["trans-%s-q1-q2" % cat]
    p4 = p3 + _DESPESA["trans-%s-q3-q4" % cat]
    p5 = p4 + _DESPESA["trans-%s-q4-q5" % cat]
    return [max(D(0), p) for p in (p1, p2, p3, p4, p5)]


_PESOS = {cat: _pesos(cat) for cat in CATEGORIAS}


def _pesos_quintil(q):
    """Pesos das 13 categorias no quintil q (0 a 4), normalizados para somar 100."""
    bruto = [_PESOS[cat][q] for cat in CATEGORIAS]
    soma = sum(bruto)
    return [p * 100 / soma for p in bruto]


def calcula(salario_mensal, tenho_carro=False, tenho_casa=False):
    """Parte 1 mais o lado do gasto: quintil, poupança, gasto, IVA e, com os interruptores, ISP, IMI e IUC."""
    r = calcula_salario(salario_mensal)
    liquido = r["liquido"]
    quintil = _quintil(liquido)
    # poupança = max(0, 1 − despesa do quintil ÷ líquido), razão 0–1 com 4 casas.
    # Pressuposto: a pessoa é um agregado de uma pessoa (adulto equivalente = 1).
    # Sem líquido positivo a poupança não se define: fica 0.
    if liquido <= 0:
        poupanca = D(0)
    else:
        poupanca = max(D(0), D(1) - DESPESA_QUINTIL[quintil - 1] / liquido).quantize(D("0.0001"), ROUND_HALF_UP)
    gasto = liquido * (1 - poupanca)
    # O gasto já traz o IVA embutido nos preços; o valor tributável exclui o próprio imposto
    # (CIVA art. 16.º): extrai-se do preço final, base × taxa/(100+taxa).
    iva = sum(
        (gasto * (peso / 100) * (_IVA["iva-cat-" + cat] / (100 + _IVA["iva-cat-" + cat]))
         for cat, peso in zip(CATEGORIAS, _pesos_quintil(quintil - 1))),
        D(0),
    )
    # ISP: litros = gasto anual em combustível ÷ preço da gasolina 95; × (taxa + adicionamento
    # de CO2, que se paga à parte da taxa — CIEC art. 92.º-A) por 1 000 l
    litros = _REF["despesa-combustivel-072"] / _COMB_PRECO["preco-gasolina-95"]
    isp = litros * (_COMBUSTIVEIS["isp-gasolina-sem-chumbo"]
                    + _COMBUSTIVEIS["co2-gasolina"]) / 1000 if tenho_carro else D(0)
    imi = _REF["imi-medio-predio-urbano"] if tenho_casa else D(0)
    # IUC: carro de exemplo da ficha impostos/iuc.json (1 200 cm³, 120 g/km NEDC, 2020, coeficiente 1,15)
    iuc = D("111.46") if tenho_carro else D(0)
    r.update({
        "quintil": quintil,
        "despesa_quintil": cents(DESPESA_QUINTIL[quintil - 1]),
        "poupanca": poupanca,
        "gasto": cents(gasto),
        "iva": cents(iva),
        "isp": cents(isp),
        "imi": cents(imi),
        "iuc": iuc,
    })
    return r
