"""O estado do simulador: a frase anuncia-se a leitores de ecrã, o número leva «€», o campo
limita-se a 100 000, a legenda deixa o `hidden` esconder as linhas desligadas, a borda do
campo tem contraste (cinza) e a barra não dá scroll horizontal a 320 px.

Lê o `site/dist/simulador/index.html` (construído de fresco se faltar) — é o HTML que o
visitante recebe, com o CSS e o script que a página traz.
"""
import pathlib
import re
import subprocess

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
PAGINA = SITE / "dist" / "simulador" / "index.html"

NBSP = "\u00a0"


@pytest.fixture(scope="module")
def html():
    if not PAGINA.exists():
        proc = subprocess.run(
            ["npm", "run", "build"], cwd=SITE, capture_output=True, text=True, timeout=280,
        )
        assert proc.returncode == 0, "npm run build saiu %d:\n%s" % (
            proc.returncode, proc.stderr[-2000:])
    return PAGINA.read_text(encoding="utf-8")


def _normaliza(texto):
    return texto.replace(NBSP, " ").replace("&nbsp;", " ")


def _css_da_pagina(html):
    # O CSS que a página traz: os <style> embutidos e os ficheiros _astro/*.css ligados.
    bloco = " ".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
    for href in re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+\.css)"', html):
        ficheiro = PAGINA.parent.parent / href.lstrip("/")
        if ficheiro.exists():
            bloco += " " + ficheiro.read_text(encoding="utf-8")
    return bloco


def _script_da_pagina(html):
    # Os embutidos e, se a build o puser à parte (passa dos 4 kB), o ficheiro _astro/*.js ligado.
    bloco = " ".join(re.findall(r"<script(?![^>]*application/json)[^>]*>(.*?)</script>", html, re.S))
    for src in re.findall(r'<script type="module" src="([^"]+)"', html):
        bloco += " " + (PAGINA.parent.parent / src.lstrip("/")).read_text(encoding="utf-8")
    return bloco


def test_a_frase_e_uma_regiao_viva(html):
    m = re.search(r'<p class="frase"([^>]*)>(.*?)</p>', html, re.S)
    assert m, "não há <p class=\"frase\"> no simulador"
    assert 'role="status"' in m.group(1), "a frase tem de ser role=\"status\""
    assert _normaliza(m.group(2)).strip().endswith("€ vão para impostos."), \
        "a frase acaba «%s»" % _normaliza(m.group(2)).strip()[-40:]


def test_o_campo_tem_maximo_100000(html):
    m = re.search(r'<input[^>]*id="salario"[^>]*>', html)
    assert m, "não há input#salario"
    assert 'max="100000"' in m.group(0), "o input#salario não tem max=\"100000\""


def _regras(css):
    # (seletor, corpo) de cada regra. O Astro põe [data-astro-cid-…] nos seletores e o build
    # minifica, por isso não se procura a forma exacta: procura-se o seletor pelas partes.
    return [(s.strip(), c) for s, c in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def _regra(css, *partes):
    # A primeira regra cujo seletor tem todas as partes (sem contar atributos de âmbito).
    for seletor, corpo in _regras(css):
        if all(p in seletor for p in partes):
            return corpo
    return None


def test_a_legenda_respeita_o_hidden(html):
    css = _css_da_pagina(html)
    corpo = _regra(css, "legenda", "li", "[hidden]")
    assert corpo and re.search(r"display:\s*none", corpo), \
        "falta a regra `.legenda li[hidden] { display: none }`"


def test_a_barra_nao_da_scroll_horizontal(html):
    css = _css_da_pagina(html)
    corpo = _regra(css, "barra-papel")
    assert corpo and re.search(r"overflow-x:\s*clip", corpo), \
        "o .barra-papel não tem overflow-x: clip"


def test_a_borda_do_campo_e_cinza(html):
    css = _css_da_pagina(html)
    corpo = _regra(css, "salario", "input")
    assert corpo and re.search(r"border:\s*1px solid var\(--cinza\)", corpo), \
        "a borda do campo não é var(--cinza)"


def test_o_script_tem_os_dois_estados_com_frase(html):
    script = _normaliza(_script_da_pagina(html))
    assert "Escreve o teu salário bruto mensal" in script, \
        "falta a frase do campo vazio/inválido no script"
    assert "Acima de 100 000 €" in script, "falta a frase do valor acima de 100 000 € no script"


def test_o_script_tem_o_estado_abaixo_do_minimo(html):
    script = _normaliza(_script_da_pagina(html))
    assert re.search(r"Abaixo de.{0,200}não simulamos", script, re.S), \
        "o script não tem o ramo «Abaixo de … não simulamos»"
    assert "Abaixo de 920" not in script, "o mínimo está cravado no script, tem de vir do constroi"
    assert "setTimeout" in script and "clearTimeout" in script, \
        "o desenho do salário não é atrasado (setTimeout/clearTimeout)"
