"""Com BASE_PATH=/impostos (o GitHub Pages de camarneiro.com), todos os links
internos levam o prefixo. Faz um build à parte, para uma pasta temporária,
para não mexer no dist do site."""
import os
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"


@pytest.fixture(scope="module")
def dist_com_prefixo(tmp_path_factory):
    saida = tmp_path_factory.mktemp("dist-impostos") / "dist"
    ambiente = {**os.environ, "BASE_PATH": "/impostos"}
    subprocess.run(
        ["npx", "astro", "build", "--outDir", str(saida)],
        cwd=SITE, env=ambiente, check=True, capture_output=True, timeout=170,
    )
    return saida


def test_links_internos_levam_o_prefixo(dist_com_prefixo):
    paginas = list(dist_com_prefixo.rglob("*.html"))
    assert paginas, "o build com BASE_PATH não gerou páginas"
    sem_prefixo = []
    for pagina in paginas:
        for href in re.findall(r'href="(/[^"]*)"', pagina.read_text(encoding="utf-8")):
            if not (href == "/impostos" or href.startswith("/impostos/")):
                sem_prefixo.append(f"{pagina.relative_to(dist_com_prefixo)}: {href}")
    assert not sem_prefixo, "links sem /impostos:\n" + "\n".join(sem_prefixo[:20])


def test_logotipo_e_menu_com_prefixo(dist_com_prefixo):
    index = (dist_com_prefixo / "index.html").read_text(encoding="utf-8")
    assert 'href="/impostos/simulador/"' in index
    assert 'href="/impostos/"' in index


def test_ferramenta_dos_agentes_com_prefixo(dist_com_prefixo):
    index = (dist_com_prefixo / "index.html").read_text(encoding="utf-8")
    assert '"/impostos/ferramenta.js"' in index
    assert '"/impostos/simulador/"' in (dist_com_prefixo / "ferramenta.js").read_text(encoding="utf-8")
