"""A conta em JS (`site/src/lib/simula.ts`) tem de dar os mesmos números que o Python.

O `test_simula_js.mjs` corre a grelha do bilhete em node — o TS usa a leitura por
omissão das fontes (sobe pastas até `conteudo/fontes/`) —, crava os valores do
Python e imprime os campos completos numa linha «RESULTADO:». Aqui o node corre
por subprocess (e o teste falha se falhar) e cada número sai conferido contra o
`ferramentas/simula.py` a sério, com e sem os interruptores (carro, casa).
"""
import json
import pathlib
import subprocess
import sys
from decimal import Decimal as D

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import simula  # noqa: E402


def _js():
    """Corre o .mjs em node e devolve a grelha («RESULTADO:») que ele imprimiu."""
    proc = subprocess.run(
        ["node", str(RAIZ / "testes" / "test_simula_js.mjs")],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, "node saiu %d:\n%s\n%s" % (proc.returncode, proc.stdout, proc.stderr)
    assert "JS = Python OK" in proc.stdout, proc.stdout
    for linha in proc.stdout.splitlines():
        if linha.startswith("RESULTADO: "):
            return json.loads(linha[len("RESULTADO: "):])
    pytest.fail("o node não imprimiu «RESULTADO:»")


def _confere(js, py, etiqueta):
    # Decimal aqui: «0» e «0.00» são o mesmo número (o iuc do Python, sem carro, é «0»).
    for campo in ("bruto", "ss_trabalhador", "ss_patrao", "deducao", "coletavel", "irs", "liquido",
                  "despesa_quintil", "poupanca", "gasto", "iva", "isp", "imi", "iuc"):
        assert D(js[campo]) == D(str(py[campo])), (
            "%s: %s é %s, o Python diz %s" % (etiqueta, campo, js[campo], py[campo])
        )
    assert js["quintil"] == py["quintil"], (
        "%s: quintil é %s, o Python diz %s" % (etiqueta, js["quintil"], py["quintil"])
    )


def test_js_da_o_mesmo_que_python():
    for linha in _js():
        sal = linha["salario"]
        _confere(linha["sem"], simula.calcula(sal), str(sal))
        _confere(linha["com"], simula.calcula(sal, True, True), "%d com carro e casa" % sal)


def test_salario_minimo_do_espelho():
    assert str(simula.SALARIO_MINIMO) == "920.00"
