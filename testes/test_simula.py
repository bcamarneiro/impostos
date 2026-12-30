"""A conta de referência do simulador do salário (`ferramentas/simula.py`), parte 1.

Cada salário tem a conta escrita à mão: bruto (14 meses), SS do trabalhador (11 %), SS do patrão
(23,75 %), dedução (máximo entre 4 587,09 € e a SS anual), coletável, IRS (regra das duas partes,
art. 68.º) e líquido. O mínimo de existência (art. 70.º) isenta o bruto anual até 12 880 €; um cêntimo
acima, o IRS incide só sobre a parte da coletável que exceder o abatimento, que desce 2,60 € por cada €
de bruto acima do referencial (art. 70.º, n.º 2, alínea b). Da coleta deduz-se o tecto legal das despesas
gerais familiares (art. 78.º-B), 250 € por titular — pressuposto: a pessoa atinge o tecto.
"""
import json
import pathlib
import sys
from decimal import ROUND_HALF_UP, Decimal as D

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import simula  # noqa: E402

# A taxa do ISP muda por portaria, quase todas as semanas: lê-se da fonte e a conta faz-se aqui,
# sem o simula. 1 782 € de combustível ÷ 1,823 € por litro × (taxa + adicionamento de CO2) ÷ 1 000.
_TAXAS = {n["id"]: D(str(n["valor"])) for n in json.loads(
    (RAIZ / "conteudo" / "fontes" / "combustiveis.json").read_text(encoding="utf-8"))["numeros"]}
ISP_DO_CARRO = (D("1782") / D("1.823") * (_TAXAS["isp-gasolina-sem-chumbo"] + _TAXAS["co2-gasolina"])
                / 1000).quantize(D("0.01"), ROUND_HALF_UP)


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


def test_920_um_centimo_acima_do_minimo():
    # bruto 920,01 × 14 = 12 880,14; SS 1 416,82; dedução 4 587,09; coletável 8 293,05
    # abatimento (art. 70.º, n.º 2, alínea b): 12 880 − 2,60 × (12 880,14 − 12 880) − 2 049,18 − 4 587,09 = 6 243,366
    # coletável a tributar 8 293,05 − 6 243,366 = 2 049,684 → × 12,2 % = 250,061448 → coleta 250,06
    # dedução à coleta (art. 78.º-B, tecto 250): 250,06 − 250 = 0,06 (o tecto morde, não zera)
    r = simula.calcula_salario("920.01")
    assert r["bruto"] == D("12880.14")
    assert r["ss_trabalhador"] == D("1416.82")
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("8293.05")
    assert r["irs"] == D("0.06")
    assert r["liquido"] == D("11463.26")             # 12 880,14 − 1 416,82 − 0,06


def test_921_fronteira_da_alinea_b_irs_positivo():
    # bruto 921 × 14 = 12 894,00; SS 1 418,34; SS patrão 3 062,33; dedução 4 587,09; coletável 8 306,91
    # abatimento (art. 70.º, n.º 2, alínea b): 12 880 − 2,60 × 14 − 2 049,18 − 4 587,09 = 6 207,33
    # coletável a tributar 8 306,91 − 6 207,33 = 2 099,58 → × 12,2 % = 256,14876 → coleta 256,15
    # dedução à coleta (art. 78.º-B, tecto 250): 256,15 − 250 = 6,15
    r = simula.calcula_salario("921")
    assert r["bruto"] == D("12894.00")
    assert r["ss_trabalhador"] == D("1418.34")
    assert r["ss_patrao"] == D("3062.33")
    assert r["coletavel"] == D("8306.91")
    assert r["irs"] == D("6.15")
    assert r["liquido"] == D("11469.51")             # 12 894,00 − 1 418,34 − 6,15


def test_970_deducao_coleta_morde_sem_zerar():
    # bruto 970 × 14 = 13 580,00; SS 1 493,80; dedução 4 587,09; coletável 8 992,91
    # abatimento (art. 70.º, n.º 2, alínea b): 12 880 − 2,60 × 700 − 2 049,18 − 4 587,09 = 4 423,73
    # coletável a tributar 8 992,91 − 4 423,73 = 4 569,18 ≤ 8 059 → à taxa média do 1.º: 4 569,18 × 0,122 = 557,44
    # dedução à coleta (art. 78.º-B, tecto 250): 557,44 − 250 = 307,44 (o tecto morde, não zera)
    r = simula.calcula_salario("970")
    assert r["bruto"] == D("13580.00")
    assert r["ss_trabalhador"] == D("1493.80")
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("8992.91")
    assert r["irs"] == D("307.44")
    assert r["liquido"] == D("11778.76")             # 13 580 − 1 493,80 − 307,44


def test_1000_abatimento_acima_do_minimo():
    # bruto 1 000 × 14 = 14 000,00; SS 1 540,00; dedução 4 587,09 (> 1 540); coletável 9 412,91
    # abatimento (art. 70.º, n.º 2, alínea b): 12 880 − 2,60 × 1 120 − 2 049,18 − 4 587,09 = 3 331,73
    # coletável a tributar 9 412,91 − 3 331,73 = 6 081,18 ≤ 8 059 → à taxa média do 1.º: 6 081,18 × 0,122 = 741,90
    # dedução à coleta (art. 78.º-B, tecto 250): 741,90 − 250 = 491,90
    r = simula.calcula("1000")
    assert r["bruto"] == D("14000.00")
    assert r["ss_trabalhador"] == D("1540.00")
    assert r["ss_patrao"] == D("3325.00")            # 14 000 × 23,75 %
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("9412.91")
    assert r["irs"] == D("491.90")
    assert r["liquido"] == D("11968.10")             # 14 000 − 1 540 − 491,90


def test_1050_alinea_c_declive_menor():
    # bruto 1 050 × 14 = 14 700,00 > L (14 628,01); SS 1 617,00; dedução 4 587,09; coletável 10 112,91
    # abatimento (art. 70.º, n.º 2, alínea c): 14 628,01 − 8 342 − 1,35 × 71,99 − 4 587,09 = 1 601,7335
    # coletável a tributar 10 112,91 − 1 601,7335 = 8 511,1765 → 8 342 à taxa média do 1.º (12,2 %)
    # + 169,1765 à normal do 2.º (15,2 %): 8 342 × 0,122 = 1 017,724; 169,1765 × 0,152 = 25,71483; soma 1 043,43883
    # dedução à coleta (art. 78.º-B, tecto 250): 1 043,44 − 250 = 793,44
    r = simula.calcula_salario("1050")
    assert r["bruto"] == D("14700.00")
    assert r["ss_trabalhador"] == D("1617.00")
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("10112.91")
    assert r["irs"] == D("793.44")
    assert r["liquido"] == D("12289.56")           # 14 700 − 1 617 − 793,44


def test_1100_alinea_c():
    # bruto 1 100 × 14 = 15 400,00 > L; SS 1 694,00; dedução 4 587,09; coletável 10 812,91
    # abatimento (art. 70.º, n.º 2, alínea c): 14 628,01 − 8 342 − 1,35 × 771,99 − 4 587,09 = 656,7335
    # coletável a tributar 10 812,91 − 656,7335 = 10 156,1765 → 8 342 × 0,122 = 1 017,724
    # + 1 814,1765 × 0,152 = 275,75483; soma 1 293,47883
    # dedução à coleta (art. 78.º-B, tecto 250): 1 293,48 − 250 = 1 043,48
    r = simula.calcula_salario("1100")
    assert r["bruto"] == D("15400.00")
    assert r["ss_trabalhador"] == D("1694.00")
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("10812.91")
    assert r["irs"] == D("1043.48")
    assert r["liquido"] == D("12662.52")           # 15 400 − 1 694 − 1 043,48


def test_1434_segundo_escalao_com_terceiro():
    # bruto 1 434 × 14 = 20 076,00; SS 2 208,36; SS patrão 4 768,05; dedução 4 587,09
    # coletável 15 488,91 → 12 587 à taxa média do 2.º (13,212 %) + 2 901,91 à normal do 3.º (20,7 %)
    # 12 587 × 0,13212 = 1 662,99444; 2 901,91 × 0,207 = 600,69537; soma 2 263,68981 → coleta 2 263,69
    # dedução à coleta (art. 78.º-B, tecto 250): 2 263,69 − 250 = 2 013,69
    r = simula.calcula("1434")
    assert r["bruto"] == D("20076.00")
    assert r["ss_trabalhador"] == D("2208.36")
    assert r["ss_patrao"] == D("4768.05")
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("15488.91")
    assert r["irs"] == D("2013.69")
    assert r["liquido"] == D("15853.95")             # 20 076 − 2 208,36 − 2 013,69


def test_2500_quinto_escalao():
    # bruto 2 500 × 14 = 35 000,00; SS 3 850,00; SS patrão 8 312,50; dedução 4 587,09
    # coletável 30 412,91 → 29 397 à taxa média do 5.º (20,136 %) + 1 015,91 à normal do 6.º (34,6 %)
    # 29 397 × 0,20136 = 5 919,37992; 1 015,91 × 0,346 = 351,50486; soma 6 270,88478 → coleta 6 270,88
    # dedução à coleta (art. 78.º-B, tecto 250): 6 270,88 − 250 = 6 020,88
    r = simula.calcula("2500")
    assert r["bruto"] == D("35000.00")
    assert r["ss_trabalhador"] == D("3850.00")
    assert r["ss_patrao"] == D("8312.50")
    assert r["deducao"] == D("4587.09")
    assert r["coletavel"] == D("30412.91")
    assert r["irs"] == D("6020.88")
    assert r["liquido"] == D("25129.12")             # 35 000 − 3 850 − 6 020,88


def test_5000_deducao_passa_a_ser_a_ss():
    # bruto 5 000 × 14 = 70 000,00; SS 7 700,00 > 4 587,09 → dedução 7 700,00
    # coletável 62 300,00 → 46 566 à taxa média do 7.º (26,103 %) + 15 734 à normal do 8.º (44,6 %)
    # 46 566 × 0,26103 = 12 155,12298; 15 734 × 0,446 = 7 017,364; soma 19 172,48698 → coleta 19 172,49
    # dedução à coleta (art. 78.º-B, tecto 250): 19 172,49 − 250 = 18 922,49
    r = simula.calcula("5000")
    assert r["bruto"] == D("70000.00")
    assert r["ss_trabalhador"] == D("7700.00")
    assert r["ss_patrao"] == D("16625.00")           # 70 000 × 23,75 %
    assert r["deducao"] == D("7700.00")              # a SS passa a ser a dedução (7 700 > 4 587,09)
    assert r["coletavel"] == D("62300.00")
    assert r["irs"] == D("18922.49")
    assert r["liquido"] == D("43377.51")             # 70 000 − 7 700 − 18 922,49


def test_constantes_batem_com_o_ficheiro_de_fontes():
    # as constantes do simula.py são cópias dos números de conteudo/fontes/sim-irs-2026.json
    import json
    fontes = json.loads((RAIZ / "conteudo" / "fontes" / "sim-irs-2026.json").read_text(encoding="utf-8"))
    valores = {n["id"]: n["valor"] for n in fontes["numeros"]}
    assert simula.DEDUCAO_ESPECIFICA == D(str(valores["sim-irs-deducao-especifica"]))
    assert simula.LIMIAR_DUAS_PARTES == D(str(valores["sim-irs-limiar-duas-partes"]))
    assert simula.MINIMO_EXISTENCIA == D(str(valores["sim-irs-minimo-referencia"]))
    assert simula.DEDUCAO_COLETA == D(str(valores["sim-irs-despesas-gerais-tecto"]))
    assert simula.PARCELA_LIMITE == D(str(valores["sim-irs-minimo-abatimento-parcela-final"]))
    assert simula.LIMITE_ALINEA_C == D(str(valores["sim-irs-minimo-abatimento-alinea-c"]))
    assert simula.DECLIVE_ALINEA_C == D(str(valores["sim-irs-minimo-abatimento-declive-alinea-c"]))
    assert simula.LIMITE_ESCALAO_1 == D(str(valores["sim-irs-escalao-1-limite"]))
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
    # mesma pessoa, com os dois interruptores: o ISP é o ISP_DO_CARRO, lá em cima
    # IMI médio 193,84 €; IUC 111,46 € (ficha iuc.json, carro de exemplo)
    r = simula.calcula("920", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 2
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("11463.20")
    assert r["iva"] == D("993.17")
    assert r["isp"] == ISP_DO_CARRO
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")


def test_1000_sem_interruptores():
    # líquido 11 968,10 € (parte 1: 14 000 − 1 540 − 491,90) → quintil 2 (entre 9 572 e 12 820); despesa 18 269 > líquido → poupança 0
    # IVA linear no gasto (pesos fixos): 993,17 × 11 968,10 ÷ 11 463,20 = 1 036,91
    r = simula.calcula("1000")
    assert r["quintil"] == 2
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("11968.10")
    assert r["iva"] == D("1036.91")
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_1000_com_carro_e_casa():
    r = simula.calcula("1000", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 2
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("11968.10")
    assert r["iva"] == D("1036.91")
    assert r["isp"] == ISP_DO_CARRO
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")


def test_1434_sem_interruptores_quintil_3():
    # líquido 15 853,95 € → entre P40 (12 820) e P60 (16 342) → quintil 3; despesa 22 188 > líquido → poupança 0
    r = simula.calcula("1434")
    assert r["quintil"] == 3
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("15853.95")
    assert r["iva"] == D("1421.11")
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_1434_com_carro_e_casa():
    r = simula.calcula("1434", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 3
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("15853.95")
    assert r["iva"] == D("1421.11")
    assert r["isp"] == ISP_DO_CARRO
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")


def test_2500_sem_interruptores_quintil_5():
    # líquido 25 129,12 € > P80 (22 416) → quintil 5; despesa 34 994 > líquido → poupança 0
    r = simula.calcula("2500")
    assert r["quintil"] == 5
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("25129.12")
    assert r["iva"] == D("2166.47")
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_2500_com_carro_e_casa():
    r = simula.calcula("2500", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 5
    assert r["poupanca"] == D("0.0000")
    assert r["gasto"] == D("25129.12")
    assert r["iva"] == D("2166.47")
    assert r["isp"] == ISP_DO_CARRO
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")


def test_5000_sem_interruptores_com_poupanca():
    # líquido 43 377,51 €, quintil 5; despesa 34 994 → poupança 1 − 34 994 ÷ 43 377,51 = 0,1933 (4 casas)
    # gasto = 43 377,51 × (1 − 0,1933) = 34 992,64 €
    r = simula.calcula("5000")
    assert r["quintil"] == 5
    assert r["poupanca"] == D("0.1933")
    assert r["gasto"] == D("34992.64")
    assert r["iva"] == D("3016.84")
    assert r["isp"] == D("0.00")
    assert r["imi"] == D("0.00")
    assert r["iuc"] == D("0.00")


def test_5000_com_carro_e_casa():
    r = simula.calcula("5000", tenho_carro=True, tenho_casa=True)
    assert r["quintil"] == 5
    assert r["poupanca"] == D("0.1933")
    assert r["gasto"] == D("34992.64")
    assert r["iva"] == D("3016.84")
    assert r["isp"] == ISP_DO_CARRO
    assert r["imi"] == D("193.84")
    assert r["iuc"] == D("111.46")
