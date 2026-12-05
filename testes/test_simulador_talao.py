"""O talão da /simulador, construído de fresco, reparte o gasto como a conta diz.

Os pesos das 13 categorias (`data-talao-pesos` no `site/dist/simulador/index.html`) são
normalizados DENTRO de cada quintil: em cada coluna somam 100, como o `pesosQuintil` do
`simula.ts`. Com o salário de amostra (1000 €, quintil 2) as linhas do talão somam o gasto
da conta e o IVA das linhas bate com o IVA da conta (1 036,91 €).
"""
import json
import pathlib
import re
import subprocess
import sys
from decimal import Decimal as D

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
PAGINA = SITE / "dist" / "simulador" / "index.html"
sys.path.insert(0, str(RAIZ / "ferramentas"))
import simula  # noqa: E402

FONTES = RAIZ / "conteudo" / "fontes"
SALARIO_AMOSTRA = 1000


@pytest.fixture(scope="module")
def pesos_do_dist():
    proc = subprocess.run(
        ["npm", "run", "build"],
        cwd=SITE,
        capture_output=True,
        text=True,
        timeout=280,
    )
    assert proc.returncode == 0, "npm run build saiu %d:\n%s\n%s" % (
        proc.returncode, proc.stdout[-2000:], proc.stderr[-2000:])
    html = PAGINA.read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" data-talao-pesos>(.*?)</script>', html, re.S)
    assert m, "o dist/simulador/index.html não tem o data-talao-pesos"
    return json.loads(m.group(1))


def _taxas():
    lista = json.loads((FONTES / "sim-iva-categorias.json").read_text(encoding="utf-8"))["numeros"]
    return {n["id"]: D(str(n["valor"])) for n in lista if n["id"].startswith("iva-cat-")}


def test_cada_quintil_soma_100(pesos_do_dist):
    # pesos_do_dist: 13 linhas (categorias) × 5 colunas (quintis).
    assert len(pesos_do_dist) == 13
    for q in range(5):
        soma = sum(D(str(linha[q])) for linha in pesos_do_dist)
        assert abs(soma - 100) < D("0.01"), "quintil %d soma %s, devia somar 100" % (q + 1, soma)


def test_linhas_do_talao_batem_com_gasto_e_iva_da_conta(pesos_do_dist):
    conta = simula.calcula(SALARIO_AMOSTRA)
    quintil = int(conta["quintil"])
    gasto = D(str(conta["gasto"]))
    taxas = _taxas()
    ids = ["iva-cat-%02d" % (i + 1) for i in range(13)]
    linhas_euros = []
    iva_linhas = D(0)
    for i, linha in enumerate(pesos_do_dist):
        peso = D(str(linha[quintil - 1]))
        euros = gasto * peso / 100
        taxa = taxas[ids[i]]
        linhas_euros.append(euros)
        iva_linhas += euros * taxa / (100 + taxa)
    # Treze linhas arredondadas aos cêntimos: a folga é de uns cêntimos, não de euros.
    assert abs(sum(linhas_euros) - gasto) < D("0.20"), (
        "as linhas somam %s, o gasto da conta é %s" % (sum(linhas_euros), gasto))
    assert abs(iva_linhas - D(str(conta["iva"]))) < D("0.20"), (
        "o IVA das linhas soma %s, o da conta é %s" % (iva_linhas, conta["iva"]))
