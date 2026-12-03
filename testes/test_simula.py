"""A conta de referência do simulador do salário (`ferramentas/simula.py`), parte 1.

Cada salário tem a conta escrita à mão: bruto (14 meses), SS do trabalhador (11 %), SS do patrão
(23,75 %), dedução (máximo entre 4 587,09 € e a SS anual), coletável, IRS (regra das duas partes,
art. 68.º) e líquido. O mínimo de existência (art. 70.º) isenta o bruto anual até 12 880 €.
"""
import pathlib
import sys
from decimal import Decimal as D

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import simula  # noqa: E402


def test_920_esta_no_minimo_de_existencia():
    # bruto 920 × 14 = 12 880,00 = mínimo → IRS 0 (art. 70.º); coletável 8 292,91 não conta
    r = simula.calcula("920")
    assert r["bruto"] == D("12880.00")
    assert r["ss_trabalhador"] == D("1416.80")       # 12 880 × 11 %
    assert r["ss_patrao"] == D("3059.00")            # 12 880 × 23,75 %
    assert r["deducao"] == D("4587.09")              # max(4 587,09; 1 416,80)
    assert r["coletavel"] == D("8292.91")            # 12 880 − 4 587,09
    assert r["irs"] == D("0.00")
    assert r["liquido"] == D("11463.20")             # 12 880 − 1 416,80 − 0


def test_1000_primeiro_escalao_e_segundo():
    # bruto 1 000 × 14 = 14 000,00; SS 1 540,00; dedução 4 587,09 (> 1 540)
    # coletável 9 412,91 > 8 059 → 8 342 à taxa média do 1.º (12,200 %) + 1 070,91 à normal do 2.º (15,2 %)
    # 8 342 × 0,122 = 1 017,724; 1 070,91 × 0,152 = 162,77832; soma 1 180,50232 → 1 180,50
    r = simula.calcula("1000")
    assert r["bruto"] == D("14000.00")
    assert r["ss_trabalhador"] == D("1540.00")
    assert r["ss_patrao"] == D("3325.00")            # 14 000 × 23,75 %
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("9412.91")
    assert r["irs"] == D("1180.50")
    assert r["liquido"] == D("11279.50")             # 14 000 − 1 540 − 1 180,50


def test_1434_segundo_escalao_com_terceiro():
    # bruto 1 434 × 14 = 20 076,00; SS 2 208,36; SS patrão 4 768,05; dedução 4 587,09
    # coletável 15 488,91 → 12 587 à taxa média do 2.º (13,212 %) + 2 901,91 à normal do 3.º (20,7 %)
    # 12 587 × 0,13212 = 1 662,99444; 2 901,91 × 0,207 = 600,69537; soma 2 263,68981 → 2 263,69
    r = simula.calcula("1434")
    assert r["bruto"] == D("20076.00")
    assert r["ss_trabalhador"] == D("2208.36")
    assert r["ss_patrao"] == D("4768.05")
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("15488.91")
    assert r["irs"] == D("2263.69")
    assert r["liquido"] == D("15603.95")             # 20 076 − 2 208,36 − 2 263,69


def test_2500_quinto_escalao():
    # bruto 2 500 × 14 = 35 000,00; SS 3 850,00; SS patrão 8 312,50; dedução 4 587,09
    # coletável 30 412,91 → 29 397 à taxa média do 5.º (20,136 %) + 1 015,91 à normal do 6.º (34,6 %)
    # 29 397 × 0,20136 = 5 919,37992; 1 015,91 × 0,346 = 351,50486; soma 6 270,88478 → 6 270,88
    r = simula.calcula("2500")
    assert r["bruto"] == D("35000.00")
    assert r["ss_trabalhador"] == D("3850.00")
    assert r["ss_patrao"] == D("8312.50")
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("30412.91")
    assert r["irs"] == D("6270.88")
    assert r["liquido"] == D("24879.12")             # 35 000 − 3 850 − 6 270,88


def test_5000_deducao_passa_a_ser_a_ss():
    # bruto 5 000 × 14 = 70 000,00; SS 7 700,00 > 4 587,09 → dedução 7 700,00
    # coletável 62 300,00 → 46 566 à taxa média do 7.º (26,103 %) + 15 734 à normal do 8.º (44,6 %)
    # 46 566 × 0,26103 = 12 155,12298; 15 734 × 0,446 = 7 017,364; soma 19 172,48698 → 19 172,49
    r = simula.calcula("5000")
    assert r["bruto"] == D("70000.00")
    assert r["ss_trabalhador"] == D("7700.00")
    assert r["ss_patrao"] == D("16625.00")           # 70 000 × 23,75 %
    assert r["deducao"] == D("7700.00")              # a SS passa a ser a dedução (7 700 > 4 587,09)
    assert r["coletavel"] == D("62300.00")
    assert r["irs"] == D("19172.49")
    assert r["liquido"] == D("43127.51")             # 70 000 − 7 700 − 19 172,49


def test_constantes_batem_com_o_ficheiro_de_fontes():
    # as constantes do simula.py são cópias dos números de conteudo/fontes/sim-irs-2026.json
    import json
    fontes = json.loads((RAIZ / "conteudo" / "fontes" / "sim-irs-2026.json").read_text(encoding="utf-8"))
    valores = {n["id"]: n["valor"] for n in fontes["numeros"]}
    assert simula.DEDUCAO_ESPECIFICA == D(str(valores["sim-irs-deducao-especifica"]))
    assert simula.LIMIAR_DUAS_PARTES == D(str(valores["sim-irs-limiar-duas-partes"]))
    assert simula.MINIMO_EXISTENCIA == D(str(valores["sim-irs-minimo-referencia"]))
    for k in range(1, 9):
        assert simula.LIMITES[k - 1] == D(str(valores[f"sim-irs-escalao-{k}-limite"]))
        assert simula.TAXA_MEDIA[k - 1] == D(str(valores[f"sim-irs-escalao-{k}-taxa-media"]))
    for k in range(1, 10):
        assert simula.TAXA_NORMAL[k - 1] == D(str(valores[f"sim-irs-escalao-{k}-taxa"]))


# --- parte 2: o lado do gasto (quintil, poupança, IVA, ISP, IMI, IUC) ---
# Pressuposto: a pessoa é um agregado de uma pessoa. Quintil pelo líquido anual (cortes P20…P80 de
# sim-rendimento-quintil); despesa da média do quintil (sim-despesa-ine); poupança = max(0, 1 − despesa ÷ líquido).
# IVA: extracção do imposto do preço final, base × taxa/(100+taxa) — o gasto já traz o IVA
# nos preços (CIVA art. 16.º; taxas em sim-iva-categorias). ISP, IMI e IUC só com os interruptores.


def test_920_sem_interruptores_quintil_2_sem_poupanca():
    # líquido 11 463,20 € (parte 1): entre P20 (9 572) e P40 (12 820) → quintil 2
    # despesa do 2.º quintil 18 269 > líquido → poupança 0; gasto = líquido 11 463,20
    r = simula.calcula("920")
    assert r["quintil"] == 2
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("11463.20")
    assert r["iva"] == D("993.17")                   # soma das 13 categorias pesadas, ao cêntimo
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_920_com_carro_e_casa():
    # mesma pessoa, com os dois interruptores: ISP 1 782 ÷ 1,823 = 977,51 l; × 459,95 €/1 000 l = 449,61 €
    # mais o adicionamento de CO2 × 159,11 €/1 000 l = 155,53 € (CIEC art. 92.º-A) → 605,14 €
    # IMI médio 193,84 €; IUC 111,46 € (ficha iuc.json, carro de exemplo)
    r = simula.calcula("920", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 2
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("11463.20")
    assert r["iva"] == D("993.17")
    assert r["isp"] == D("605.14")
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")


def test_1000_sem_interruptores():
    # líquido 11 279,50 € → quintil 2 (entre 9 572 e 12 820); despesa 18 269 > líquido → poupança 0
    r = simula.calcula("1000")
    assert r["quintil"] == 2
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("11279.50")
    assert r["iva"] == D("977.25")
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_1000_com_carro_e_casa():
    r = simula.calcula("1000", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 2
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("11279.50")
    assert r["iva"] == D("977.25")
    assert r["isp"] == D("605.14")
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")


def test_1434_sem_interruptores_quintil_3():
    # líquido 15 603,95 € → entre P40 (12 820) e P60 (16 342) → quintil 3; despesa 22 188 > líquido → poupança 0
    r = simula.calcula("1434")
    assert r["quintil"] == 3
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("15603.95")
    assert r["iva"] == D("1398.70")
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_1434_com_carro_e_casa():
    r = simula.calcula("1434", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 3
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("15603.95")
    assert r["iva"] == D("1398.70")
    assert r["isp"] == D("605.14")
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")


def test_2500_sem_interruptores_quintil_5():
    # líquido 24 879,12 € > P80 (22 416) → quintil 5; despesa 34 994 > líquido → poupança 0
    r = simula.calcula("2500")
    assert r["quintil"] == 5
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("24879.12")
    assert r["iva"] == D("2144.92")
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_2500_com_carro_e_casa():
    r = simula.calcula("2500", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 5
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("24879.12")
    assert r["iva"] == D("2144.92")
    assert r["isp"] == D("605.14")
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")


def test_5000_sem_interruptores_com_poupanca():
    # líquido 43 127,51 €, quintil 5; despesa 34 994 → poupança 1 − 34 994 ÷ 43 127,51 = 0,1886 (4 casas)
    # gasto = 43 127,51 × (1 − 0,1886) = 34 993,66 €
    r = simula.calcula("5000")
    assert r["quintil"] == 5
    assert r["poupanca"] == D("0.1886")
    assert r["gasto"] == D("34993.66")
    assert r["iva"] == D("3016.93")
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_5000_com_carro_e_casa():
    r = simula.calcula("5000", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 5
    assert r["poupanca"] == D("0.1886")
    assert r["gasto"] == D("34993.66")
    assert r["iva"] == D("3016.93")
    assert r["isp"] == D("605.14")
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")
