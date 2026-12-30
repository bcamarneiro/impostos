"""Cada ficha responde logo no início: o número, o ano e a fonte antes do primeiro <h2>."""
import html
import json
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
DIST = RAIZ / "site" / "dist"
FICHAS = sorted((RAIZ / "conteudo" / "impostos").glob("*.json"))

# Os números que a resposta tem de mostrar, por ficha.
ESPERADOS = {
    "iva": ["iva-taxa-normal", "iva-taxa-intermedia", "iva-taxa-reduzida"],
    "irs": ["irs-escalao-1-taxa", "irs-escalao-9-taxa"],
    "imi": ["imi-urbanos-min", "imi-urbanos-max"],
    "iuc": [],  # um exemplo com a conta feita, conferido à parte
    "combustiveis": ["isp-gasolina-sem-chumbo", "isp-gasoleo-rodoviario"],
    "seguranca-social-trabalhador": ["ss-taxa-trabalhador"],
    "seguranca-social-patrao": ["ss-taxa-patrao", "ss-taxa-global"],
}


@pytest.fixture(scope="module", autouse=True)
def dist():
    if not (DIST / "index.html").exists():
        subprocess.run(["npm", "run", "build"], cwd=RAIZ / "site", check=True, timeout=280)


def topo(ident):
    """O HTML da ficha entre o <h1> e o primeiro <h2>, e a frase da resposta."""
    pagina = (DIST / "imposto" / ident / "index.html").read_text(encoding="utf-8")
    inicio = pagina[pagina.index("<h1"):]
    bocado = html.unescape(inicio[:inicio.index("<h2")]).replace("\u00a0", " ")
    frase = re.search(r'<p class="resposta"[^>]*>(.*?)</p>', bocado, re.S)
    assert frase, f"{ident}: sem a resposta antes do primeiro <h2>"
    return pagina, bocado, frase.group(1).strip()


def escrito(valor):
    inteiro, _, casas = str(valor).partition(".")
    return f"{inteiro},{casas.ljust(2, '0')}" if casas.strip("0") else inteiro      # 475.0 mostra-se «475»


@pytest.mark.parametrize("caminho", FICHAS, ids=lambda c: c.stem)
def test_a_ficha_responde_com_numero_ano_e_fonte(caminho):
    ficha = json.loads(caminho.read_text(encoding="utf-8"))
    pagina, bocado, frase = topo(ficha["id"])
    numeros = {n["id"]: n for n in ficha["numeros"]}
    for ident in ESPERADOS[ficha["id"]]:
        assert re.search(rf"(?<![\d,]){re.escape(escrito(numeros[ident]['valor']))} [%€]", frase), (
            f"{ficha['id']}: a resposta não mostra {ident}: {frase}"
        )
    assert str(ficha["numeros"][0]["ano"]) in frase, f"sem o ano: {frase}"
    ligacoes = {(url, texto) for url, texto in re.findall(r'<a href="([^"]*)"[^>]*>(.*?)</a>', bocado, re.S)}
    for ident in ESPERADOS[ficha["id"]] or list(numeros)[:2]:
        fonte = numeros[ident]["url"], numeros[ident]["fonte"].replace("\u00a0", " ")
        assert fonte in ligacoes, f"{ficha['id']}: a resposta não cita a fonte de {ident}"
    # a description é a mesma frase
    descricao = re.search(r'<meta name="description" content="([^"]*)"', pagina).group(1)
    assert html.unescape(descricao).replace("\u00a0", " ") == frase


@pytest.mark.parametrize("caminho", FICHAS, ids=lambda c: c.stem)
def test_a_resposta_segue_o_guia(caminho):
    _, _, frase = topo(caminho.stem)
    for cada in re.split(r"(?<=[.])\s+(?=[A-ZÀ-Ú])", re.sub(r"(\d) (?=\d{3}\b)", r"\1", frase)):
        palavras = [p for p in cada.split() if re.search(r"\w", p)]
        assert len(palavras) <= 20, f"{len(palavras)} palavras: {cada}"


def test_o_exemplo_do_iuc_e_o_da_ficha():
    ficha = json.loads((RAIZ / "conteudo" / "impostos" / "iuc.json").read_text(encoding="utf-8"))
    _, _, frase = topo("iuc")
    soma = sum(n["valor"] for n in ficha["numeros"])
    total = f"{soma * 1.15:.2f}".replace(".", ",")
    assert f"{total} €" in frase and f"{total} €" in " ".join(ficha["de_onde_vem"]), frase
