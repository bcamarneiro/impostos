"""O suite de browser (testes/test_browser.mjs): decide os três ERROs da crítica de 12/12.

Corre o Chromium do Playwright sobre o dist construído. Constrói o dist só quando falta ou
está mais velho que os ficheiros de site/src/ (como a fixture paginas). Confere a linha
«RESULTADO: {json}» que o .mjs imprime: o simulador, o marcador à noite, o scroll a 320,
900, 1024, 1100 e 1440 em todas as páginas, e o h1 fora do recibo (.palco e .talao-dia)
a 900–1440 nos dois temas.
"""
import json
import os
import pathlib
import subprocess

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
DIST = SITE / "dist"
SCRIPT = RAIZ / "testes" / "test_browser.mjs"
# O Chromium do Hermes (o Playwright 1.58 aqui pede um headless_shell que não existe).
CHROMIUM = "/opt/hermes/tools/chromium-1208/chrome-linux64/chrome"


def _mais_velho_que_fonte():
    if not (DIST / "index.html").exists():
        return True
    fonte = max(p.stat().st_mtime for p in (SITE / "src").rglob("*") if p.is_file())
    return (DIST / "index.html").stat().st_mtime < fonte


@pytest.fixture(scope="module")
def resultado():
    if _mais_velho_que_fonte():
        build = subprocess.run(
            ["npm", "run", "build"], cwd=SITE, capture_output=True, text=True, timeout=280,
        )
        assert build.returncode == 0, "npm run build saiu %d:\n%s" % (
            build.returncode, build.stderr[-2000:])
    proc = subprocess.run(
        ["node", str(SCRIPT)], cwd=RAIZ, capture_output=True, text=True, timeout=280,
        env={**os.environ, "CHROMIUM_PATH": os.environ.get("CHROMIUM_PATH", CHROMIUM)},
    )
    assert proc.returncode == 0, "test_browser.mjs saiu %d:\n%s" % (
        proc.returncode, proc.stderr[-2000:])
    linha = [l for l in proc.stdout.splitlines() if l.startswith("RESULTADO: ")]
    assert linha, "o .mjs não imprimiu RESULTADO:\n" + proc.stdout[-2000:]
    return json.loads(linha[-1][len("RESULTADO: "):])


def test_simulador_mostra_numeros_e_o_minimo_certo(resultado):
    assert resultado["falhas"]["simulador"] == []


def test_marcador_cobre_a_caixa_toda_a_noite(resultado):
    assert resultado["falhas"]["marcador"] == []


def test_nenhuma_pagina_tem_scroll_horizontal(resultado):
    assert resultado["falhas"]["scroll"] == []


def test_h1_nao_entra_no_recibo(resultado):
    assert resultado["falhas"]["h1"] == []


def test_o_suite_viu_as_paginas_e_as_marcas(resultado):
    contagem = resultado["contagem"]
    assert contagem["paginas"] >= 16
    assert contagem["marcas_em_soma_e_impostos"] > 0
