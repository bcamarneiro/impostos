"""Simulador do salário (parte 1): uma pessoa solteira, sem dependentes, trabalho dependente, continente.

Os números vêm de conteudo/fontes/sim-irs-2026.json (cada constante cita o id da fonte).
Taxas em percentagem, como no ficheiro. Montantes em euros, ao cêntimo.
"""
from decimal import Decimal as D, ROUND_HALF_UP

CENT = D("0.01")
MESES = 14

# sim-irs-deducao-especifica
DEDUCAO_ESPECIFICA = D("4587.09")
# sim-irs-limiar-duas-partes
LIMIAR_DUAS_PARTES = D("8059")
# sim-irs-ias
IAS = D("537.13")
# sim-irs-minimo-12880 e sim-irs-minimo-referencia: art. 70.º n.º 1, o maior entre 12 880 € e 1,5 × 14 × IAS
MINIMO_EXISTENCIA = max(D("12880"), D("1.5") * MESES * IAS)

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


def calcula(salario_mensal):
    """Devolve o ano de um salário bruto mensal (texto ou número): bruto, SS, dedução, coletável, IRS e líquido."""
    mensal = D(str(salario_mensal))
    bruto = mensal * MESES
    ss_trabalhador = bruto * TAXA_SS_TRABALHADOR / 100
    ss_patrao = bruto * TAXA_SS_PATRAO / 100
    deducao = max(DEDUCAO_ESPECIFICA, ss_trabalhador)
    coletavel = bruto - deducao
    if bruto <= MINIMO_EXISTENCIA:
        irs = D("0")
    else:
        irs = irs_da_coletavel(coletavel)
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
