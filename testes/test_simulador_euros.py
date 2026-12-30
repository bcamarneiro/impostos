"""O script de desenho da /simulador, construído de fresco, põe os euros como a norma escreve.

O `site/dist/simulador/index.html` traz o `<script type="module">` minificado. Este teste
constrói o site, tira de lá a função `euros` (cêntimos → texto) e a `aoCentimo` que vem logo
a seguir, e corre-as em node. Prova que 491.90 (o IRS de 1000 € em euros, como o `calcula`
devolve) sai «491,90 €» e não «4,92 €». Se alguém voltar a passar euros a `euros` sem os
converter, este teste apanha-o.
"""
import json
import pathlib
import re
import subprocess

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
PAGINA = SITE / "dist" / "simulador" / "index.html"

NBSP = "\u00a0"

# O que «euros(aoCentimo(v))» tem de dar: valor em euros (texto, como o calcula devolve) → texto
# da página. 1540.00 são 1 540 € (com o separador de milhares), não 15,40 €.
CASOS = [
    ("491.90", "491,90" + NBSP + "€"),
    ("616.49", "616,49" + NBSP + "€"),
    ("1540.00", "1" + NBSP + "540,00" + NBSP + "€"),
    ("0.00", "0,00" + NBSP + "€"),
]


@pytest.fixture(scope="module")
def script_do_dist():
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
    # Embutido na página ou, se passa dos 4 kB, num ficheiro à parte: depende da build.
    m = re.search(r'<script type="module"(?: src="([^"]+)")?>(.*?)</script>', html, re.S)
    assert m, "o dist/simulador/index.html não tem <script type=\"module\">"
    if m.group(1):
        return (PAGINA.parent.parent / m.group(1).lstrip("/")).read_text(encoding="utf-8")
    return m.group(2)


def _conversao(script):
    """Devolve (euros, aoCentimo) como texto de função JS, tirados do script minificado."""
    euros = re.search(r"(?:^|[,;=\s])\w+=(e=>\{let t=String\(Math\.abs.*?\})\s*,", script, re.S)
    assert euros, "não encontrei a função euros no script do dist"
    depois = script[euros.end():]
    ao = re.match(r"\s*(?:\w+)=(e=>[^,;]+)", depois) or re.search(r"\w+=(e=>[^,;]+)", depois)
    assert ao, "não encontrei a aoCentimo logo a seguir a euros"
    return euros.group(1), ao.group(1)


def test_script_do_dist_poe_os_euros_como_a_norma_escreve(script_do_dist, tmp_path):
    euros, ao = _conversao(script_do_dist)
    teste = tmp_path / "euros.js"
    teste.write_text(
        "const euros = %s;\nconst aoCentimo = %s;\n"
        "const entrada = %s;\n"
        "const saida = entrada.map(([v]) => euros(aoCentimo(v)));\n"
        "console.log(JSON.stringify(saida));\n"
        % (euros, ao, json.dumps([[v] for v, _ in CASOS])),
        encoding="utf-8",
    )
    proc = subprocess.run(
        ["node", str(teste)], capture_output=True, text=True, timeout=60
    )
    assert proc.returncode == 0, "node saiu %d:\n%s" % (proc.returncode, proc.stderr)
    saida = json.loads(proc.stdout.strip())
    for (valor, esperado), obtido in zip(CASOS, saida):
        assert obtido == esperado, (
            "%s: o dist põe «%s», devia pôr «%s»" % (valor, obtido, esperado)
        )
