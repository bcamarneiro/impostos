"""Os testes do conferidor de fontes (`ferramentas/confere_fontes.py`).

Nada vai à Internet: um servidor local (127.0.0.1, porta 0) serve páginas de uma pasta temporária.
Cada teste parte da ficha boa, aponta os urls ao servidor, e vê o que `confere_fontes.confere`
devolve: uma lista de problemas `caminho: campo: problema`. Lista vazia quer dizer que tudo foi conferido.
"""
import copy
import functools
import http.server
import json
import pathlib
import subprocess
import sys
import threading

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import confere_fontes  # noqa: E402

BOA = json.loads((RAIZ / "testes" / "fixtures" / "ficha-boa.json").read_text(encoding="utf-8"))
NOME = "imposto-de-exemplo.json"

CITACAO = "A taxa do imposto é de 23 %."
CITACAO_DESTINO = "A receita do imposto constitui receita geral do Estado."
CITACAO_EXEMPLO = "O imposto é calculado sobre o preço de venda."
CITACAO_PDF = "A taxa do imposto de exemplo: 23 %."


class Servidor:
    def __init__(self, pasta):
        self.pasta = pasta
        self.pedidos = []
        servidor = self

        class Manipulador(http.server.SimpleHTTPRequestHandler):
            extensions_map = {
                **http.server.SimpleHTTPRequestHandler.extensions_map,
                ".html": "text/html; charset=utf-8",
                ".pdf": "application/pdf",
            }

            def do_GET(self):
                servidor.pedidos.append(self.path)
                super().do_GET()

            def log_message(self, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(Manipulador, directory=str(pasta))
        )
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def url(self, nome):
        return f"{self.base}/{nome}"


@pytest.fixture
def servidor(tmp_path):
    pasta = tmp_path / "site"
    pasta.mkdir()
    s = Servidor(pasta)
    s.thread.start()
    yield s
    s.httpd.shutdown()
    s.httpd.server_close()
    s.thread.join(timeout=5)


def pagina(servidor, nome, corpo):
    html = f'<!doctype html><html><head><meta charset="utf-8"></head><body>{corpo}</body></html>'
    (servidor.pasta / nome).write_text(html, encoding="utf-8")


def pagina_boa(servidor, nome="taxa.html"):
    """Uma página com as três frases (número, destino, exemplo)."""
    pagina(servidor, nome, f"<p>{CITACAO}</p><p>{CITACAO_DESTINO}</p><p>{CITACAO_EXEMPLO}</p>")
    return servidor.url(nome)


def ficha_para(tmp_path, servidor, url=None, exemplo=False):
    """A ficha boa com todos os urls no servidor local. O número tem o id `taxa-a`."""
    url = url or servidor.url("taxa.html")
    f = copy.deepcopy(BOA)
    f["numeros"][0]["id"] = "taxa-a"
    f["numeros"][0]["url"] = url
    f["destino"]["url"] = url
    if exemplo:
        f["numeros"][0]["exemplo"] = {
            "texto": "Numa compra de 100 euros, pagas 23 euros de imposto.",
            "fonte": "Código de Exemplo, art. 18.º",
            "url": url,
            "citacao": CITACAO_EXEMPLO,
        }
    return f


def confere(tmp_path, ficha):
    pasta = tmp_path / "fichas"
    pasta.mkdir(exist_ok=True)
    caminho = pasta / NOME
    caminho.write_text(json.dumps(ficha, ensure_ascii=False), encoding="utf-8")
    erros = confere_fontes.confere(caminho)
    # Sem o caminho (tem o nome do teste): fica `campo: problema`.
    return [e.split(str(caminho) + ": ", 1)[1] for e in erros]


def pdf_minimo(frase):
    """Um PDF de uma página com `frase` (só ASCII, sem parênteses) em Helvetica."""
    fluxo = f"BT /F1 12 Tf 72 720 Td ({frase}) Tj ET".encode("ascii")
    objectos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(fluxo)).encode() + b" >>\nstream\n" + fluxo + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    saida = b"%PDF-1.4\n"
    posicoes = []
    for i, o in enumerate(objectos, start=1):
        posicoes.append(len(saida))
        saida += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(saida)
    saida += f"xref\n0 {len(objectos) + 1}\n".encode() + b"0000000000 65535 f \n"
    for p in posicoes:
        saida += f"{p:010d} 00000 n \n".encode()
    saida += (
        f"trailer\n<< /Size {len(objectos) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return saida


def test_citacao_na_pagina_html_passa(tmp_path, servidor):
    pagina_boa(servidor)
    assert confere(tmp_path, ficha_para(tmp_path, servidor)) == []


def test_espacos_quebras_e_etiquetas_nao_estragam(tmp_path, servidor):
    pagina(
        servidor,
        "taxa.html",
        "<p>A  taxa\n  do\timposto é de <b>23&nbsp;%</b>.</p>"
        "<p>A receita do <i>imposto</i>\n constitui receita\ngeral do Estado.</p>",
    )
    assert confere(tmp_path, ficha_para(tmp_path, servidor)) == []
    # Os espaços também se normalizam do lado da citação.
    ficha = ficha_para(tmp_path, servidor)
    ficha["numeros"][0]["citacao"] = "A taxa do   imposto é de 23\n%."
    assert confere(tmp_path, ficha) == []


def test_citacao_que_nao_esta_falha(tmp_path, servidor):
    pagina_boa(servidor)
    ficha = ficha_para(tmp_path, servidor)
    assert confere(tmp_path, ficha) == []
    ficha["numeros"][0]["citacao"] = "A taxa do imposto é de 6 %."
    erros = confere(tmp_path, ficha)
    assert len(erros) == 1, erros
    assert "citacao" in erros[0] and "taxa-a" in erros[0]


def test_pagina_que_nao_abre_falha(tmp_path, servidor):
    pagina_boa(servidor)
    ficha = ficha_para(tmp_path, servidor)
    assert confere(tmp_path, ficha) == []
    ficha["numeros"][0]["url"] = servidor.url("nao-existe.html")
    erros = confere(tmp_path, ficha)
    assert len(erros) == 1, erros
    assert "url" in erros[0] and "taxa-a" in erros[0]


def test_pagina_so_com_javascript_falha(tmp_path, servidor):
    pagina_boa(servidor)
    pagina(
        servidor,
        "app.html",
        f'<div id="app"></div><script>var t = "{CITACAO}"; document.title = t;</script>'
        f"<style>.x::after {{ content: '{CITACAO}'; }}</style>",
    )
    ficha = ficha_para(tmp_path, servidor)
    assert confere(tmp_path, ficha) == []
    ficha["numeros"][0]["url"] = servidor.url("app.html")
    erros = confere(tmp_path, ficha)
    assert len(erros) == 1, erros
    assert "sem texto" in erros[0] and "taxa-a" in erros[0]


def test_pdf_passa(tmp_path, servidor):
    pytest.importorskip("pypdf")
    (servidor.pasta / "taxa.pdf").write_bytes(pdf_minimo(CITACAO_PDF))
    pagina_boa(servidor)
    ficha = ficha_para(tmp_path, servidor)
    ficha["numeros"][0]["url"] = servidor.url("taxa.pdf")
    ficha["numeros"][0]["citacao"] = CITACAO_PDF
    assert confere(tmp_path, ficha) == []


def test_pdf_sem_a_citacao_falha(tmp_path, servidor):
    pytest.importorskip("pypdf")
    (servidor.pasta / "taxa.pdf").write_bytes(pdf_minimo(CITACAO_PDF))
    pagina_boa(servidor)
    ficha = ficha_para(tmp_path, servidor)
    ficha["numeros"][0]["url"] = servidor.url("taxa.pdf")
    ficha["numeros"][0]["citacao"] = CITACAO_PDF
    assert confere(tmp_path, ficha) == []
    ficha["numeros"][0]["citacao"] = "A taxa do imposto de exemplo: 6 %."
    erros = confere(tmp_path, ficha)
    assert len(erros) == 1, erros
    assert "citacao" in erros[0] and "taxa-a" in erros[0]


def test_destino_e_exemplo_tambem_se_conferem(tmp_path, servidor):
    pagina_boa(servidor)
    ficha = ficha_para(tmp_path, servidor, exemplo=True)
    assert confere(tmp_path, ficha) == []

    mau = copy.deepcopy(ficha)
    mau["destino"]["citacao"] = "Esta frase não está na página."
    erros = confere(tmp_path, mau)
    assert len(erros) == 1, erros
    assert "destino" in erros[0] and "citacao" in erros[0]

    mau = copy.deepcopy(ficha)
    mau["numeros"][0]["exemplo"]["citacao"] = "Esta frase também não está na página."
    erros = confere(tmp_path, mau)
    assert len(erros) == 1, erros
    assert "exemplo" in erros[0] and "citacao" in erros[0]


def test_numero_calculado_nao_se_confere(tmp_path, servidor):
    pagina_boa(servidor)
    ficha = ficha_para(tmp_path, servidor)
    ficha["numeros"].append(
        {
            "id": "total",
            "rotulo": "Imposto numa compra de 100 euros",
            "valor": 23,
            "unidade": "€",
            "ano": 2026,
            "ambito": "continente",
            "tipo": "calculado",
            "conta": "100 × 23 %",
            "parcelas": ["taxa-a"],
            # Se fosse conferido, falhava: a página não existe e a frase não está lá.
            "url": servidor.url("nao-pedir.html"),
            "citacao": "Esta frase não está em lado nenhum.",
        }
    )
    assert confere(tmp_path, ficha) == []
    assert not any("nao-pedir" in p for p in servidor.pedidos), servidor.pedidos
    assert servidor.pedidos  # e as outras fontes foram mesmo pedidas


def test_cli_ok_e_erro(tmp_path, servidor):
    programa = [sys.executable, str(RAIZ / "ferramentas" / "confere_fontes.py")]
    pagina_boa(servidor)

    (tmp_path / "bom").mkdir()
    bom = tmp_path / "bom" / NOME
    ficha = ficha_para(tmp_path, servidor)
    bom.write_text(json.dumps(ficha, ensure_ascii=False), encoding="utf-8")
    corrida = subprocess.run(programa + [str(bom)], capture_output=True, text=True)
    assert corrida.returncode == 0, corrida.stdout + corrida.stderr
    assert "OK 2 fonte(s)" in corrida.stdout

    (tmp_path / "mau").mkdir()
    mau = tmp_path / "mau" / NOME
    ficha["numeros"][0]["citacao"] = "A taxa do imposto é de 6 %."
    mau.write_text(json.dumps(ficha, ensure_ascii=False), encoding="utf-8")
    corrida = subprocess.run(programa + [str(mau)], capture_output=True, text=True)
    assert corrida.returncode == 1
    assert "citacao" in corrida.stdout


# ---------- sem espaços nem invisíveis, citação em lista, `apoio` ----------

def entrada_de_apoio(url, citacao):
    return {
        "sobre": "A frase sobre o destino da receita.",
        "fonte": "Lei de Exemplo, art. 2.º",
        "url": url,
        "citacao": citacao,
    }


def test_compara_sem_espacos_nem_invisiveis(tmp_path, servidor):
    # A página tem espaços a mais e invisíveis (a extracção de um PDF faz isto).
    pagina(
        servidor,
        "taxa.html",
        "<p>O subsídio de Desempreg o</p><p>pode afetar -se</p><p>A taxa é 12,​50 %.</p>"
        "<p>Um‌nome‍com﻿in­visíveis e espaços\ta\nmais.</p>",
    )
    casos = [
        "Desemprego",
        "afetar-se",
        "12,50",
        "Umnomecominvisíveis e espaços a mais.",
        "O subsídio de Desemprego pode afetar-se",
    ]
    for citacao in casos:
        ficha = ficha_para(tmp_path, servidor)
        ficha["numeros"][0]["citacao"] = citacao
        ficha["destino"]["citacao"] = citacao
        assert confere(tmp_path, ficha) == [], citacao
    # O mesmo do lado da citação: invisíveis e espaços a mais, a página limpa.
    pagina_boa(servidor)
    ficha = ficha_para(tmp_path, servidor)
    ficha["numeros"][0]["citacao"] = "A taxa do​ imposto  é­ de 2﻿3 %."
    assert confere(tmp_path, ficha) == []
    # Uma citação que não está continua a falhar.
    pagina(servidor, "taxa.html", "<p>O subsídio de Desempreg ado.</p>")
    ficha = ficha_para(tmp_path, servidor)
    ficha["numeros"][0]["citacao"] = "Desemprego"
    ficha["destino"]["citacao"] = "Desempreg ado"
    erros = confere(tmp_path, ficha)
    assert len(erros) == 1, erros
    assert "citacao" in erros[0] and "taxa-a" in erros[0]


def test_citacao_em_lista_confere_todas(tmp_path, servidor):
    pagina_boa(servidor)
    ficha = ficha_para(tmp_path, servidor)
    ficha["numeros"][0]["citacao"] = [CITACAO, CITACAO_EXEMPLO]
    ficha["destino"]["citacao"] = [CITACAO_DESTINO, CITACAO]
    assert confere(tmp_path, ficha) == []
    # Falta um dos textos: um problema, no campo certo.
    ficha["numeros"][0]["citacao"] = [CITACAO, "Esta frase não está na página."]
    erros = confere(tmp_path, ficha)
    assert len(erros) == 1, erros
    assert "taxa-a" in erros[0] and "citacao" in erros[0]
    # Falta o primeiro, está o segundo: também falha.
    ficha["numeros"][0]["citacao"] = ["Esta frase não está na página.", CITACAO]
    erros = confere(tmp_path, ficha)
    assert len(erros) == 1, erros
    assert "taxa-a" in erros[0] and "citacao" in erros[0]
    # No destino.
    ficha = ficha_para(tmp_path, servidor)
    ficha["destino"]["citacao"] = [CITACAO_DESTINO, "Esta frase não está na página."]
    erros = confere(tmp_path, ficha)
    assert len(erros) == 1, erros
    assert erros[0].startswith("destino.citacao"), erros


def test_apoio_tambem_se_confere(tmp_path, servidor):
    pagina_boa(servidor)
    url = servidor.url("taxa.html")
    ficha = ficha_para(tmp_path, servidor)
    ficha["apoio"] = [
        entrada_de_apoio(url, CITACAO_EXEMPLO),
        entrada_de_apoio(url, [CITACAO_EXEMPLO, CITACAO_DESTINO]),
    ]
    assert confere(tmp_path, ficha) == []

    mau = copy.deepcopy(ficha)
    mau["apoio"][1]["citacao"] = "Esta frase não está na página."
    erros = confere(tmp_path, mau)
    assert len(erros) == 1, erros
    assert erros[0].startswith("apoio[1].citacao"), erros

    mau = copy.deepcopy(ficha)
    mau["apoio"][0]["url"] = servidor.url("nao-existe.html")
    erros = confere(tmp_path, mau)
    assert len(erros) == 1, erros
    assert erros[0].startswith("apoio[0].url"), erros

    # E contam para o «OK <n> fonte(s)»: número e destino (2) mais as duas entradas.
    programa = [sys.executable, str(RAIZ / "ferramentas" / "confere_fontes.py")]
    bom = tmp_path / "apoio" / NOME
    bom.parent.mkdir()
    bom.write_text(json.dumps(ficha, ensure_ascii=False), encoding="utf-8")
    corrida = subprocess.run(programa + [str(bom)], capture_output=True, text=True)
    assert corrida.returncode == 0, corrida.stdout + corrida.stderr
    assert "OK 4 fonte(s)" in corrida.stdout
