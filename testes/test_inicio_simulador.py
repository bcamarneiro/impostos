"""O caminho para o simulador a partir do início e da /soma (achado 7 da revisão de 09/12).

No início, «Calcula o teu ano» é o único botão cheio (classe `principal`) e leva ao
simulador; os três de saída ficam em contorno. Na /soma, depois de `.leitura`, há a
linha «E o teu salário?» com a ligação «Mete o teu número no simulador →». Lê o dist
construído (de fresco se faltar), como o test_404.py.
"""
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "site" / "dist"


class Botoes(HTMLParser):
    """Recolhe as ligações (href e classe) e o texto de cada uma, por ordem."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ligacoes = []
        self._aberta = None
        self.paragrafo_salario = ""
        self._em_salario = False

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "a":
            self._aberta = {"href": d.get("href", ""), "classe": d.get("class", ""), "texto": ""}
            self.ligacoes.append(self._aberta)
        if tag == "p" and "salario-proprio" in (d.get("class") or ""):
            self._em_salario = True

    def handle_endtag(self, tag):
        if tag == "a":
            self._aberta = None
        if tag == "p":
            self._em_salario = False

    def handle_data(self, data):
        if self._aberta is not None:
            self._aberta["texto"] += data
        if self._em_salario:
            self.paragrafo_salario += data


def construir_se_faltar(*caminhos):
    if all((DIST / c).is_file() for c in caminhos):
        return
    proc = subprocess.run(
        ["npm", "run", "build"],
        cwd=RAIZ / "site",
        capture_output=True,
        text=True,
        timeout=280,
    )
    assert proc.returncode == 0, "npm run build saiu %d:\n%s" % (
        proc.returncode,
        proc.stderr[-2000:],
    )


def ler(caminho):
    p = Botoes()
    p.feed((DIST / caminho).read_text(encoding="utf-8"))
    return p


@pytest.fixture(scope="module")
def inicio():
    construir_se_faltar("index.html", "soma/index.html")
    return ler("index.html")


@pytest.fixture(scope="module")
def soma():
    construir_se_faltar("index.html", "soma/index.html")
    return ler("soma/index.html")


def test_inicio_tem_um_so_botao_cheio_para_o_simulador(inicio):
    cheios = [l for l in inicio.ligacoes if "principal" in l["classe"].split()]
    assert len(cheios) == 1
    assert cheios[0]["texto"].strip() == "Calcula o teu ano"
    assert cheios[0]["href"].rstrip("/").endswith("simulador")


def test_inicio_os_tres_de_saida_ficam_em_contorno(inicio):
    saida = ["O salário, degrau a degrau", "O que sai antes da conta", "Para onde vai o dinheiro"]
    textos = {l["texto"].strip(): l for l in inicio.ligacoes}
    for nome in saida:
        assert nome in textos, nome
        assert "principal" not in textos[nome]["classe"].split()


def test_soma_tem_a_linha_do_salario_com_ligacao_ao_simulador(soma):
    assert soma.paragrafo_salario.strip().startswith("E o teu salário? Mete o teu número no simulador →")
    ligados = [
        l for l in soma.ligacoes
        if l["texto"].strip() == "Mete o teu número no simulador →"
    ]
    assert len(ligados) == 1
    assert ligados[0]["href"].rstrip("/").endswith("simulador")


def test_talao_da_inicio_mostra_que_abriu_e_leva_o_texto_ao_ecra(inicio):
    # Achado 13: tocar numa linha abria o texto fora do ecrã, sem sinal nenhum.
    html = (DIST / "index.html").read_text(encoding="utf-8")
    assert "scrollIntoView" in html
    assert "block:'nearest'" in html or 'block:"nearest"' in html or "block: 'nearest'" in html
    assert html.count('class="sinal"') >= 3
