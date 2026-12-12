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


def test_cabecalho_a_1440_tema_na_linha_da_marca(resultado):
    assert resultado["falhas"]["cabecalho"] == []


def test_alvos_de_toque_a_390_com_44_px(resultado):
    assert resultado["falhas"]["alvos"] == []


def test_h1_da_home_cabe_em_2_linhas_sem_orfa(resultado):
    assert resultado["falhas"]["h1_linhas"] == []


def test_pilulas_coladas_ao_texto_de_apoio_a_1440(resultado):
    assert resultado["falhas"]["depois"] == []


def test_comentario_do_clamp_do_h1_diz_a_verdade():
    # index.astro:197 dizia «não à janela»: o clamp lê a janela em vw, e o comentário tem de o dizer.
    bloco = (SITE / "src" / "pages" / "index.astro").read_text(encoding="utf-8")
    comentario = [l for l in bloco.splitlines() if "O clamp" in l]
    assert comentario, "o comentário do clamp do h1 sumiu"
    assert "não à janela" not in comentario[0], comentario[0]
    assert "vw" in comentario[0] or "janela" in comentario[0], comentario[0]


def test_o_suite_viu_as_paginas_e_as_marcas(resultado):
    contagem = resultado["contagem"]
    assert contagem["paginas"] >= 16
    assert contagem["marcas_em_soma_e_impostos"] > 0


def test_quadrados_da_despesa_nao_sao_brancos(resultado):
    assert resultado["falhas"]["quadrados"] == []


def test_cabecalho_do_talao_alinha_com_os_valores(resultado):
    assert resultado["falhas"]["talao"] == []


def test_ficha_ss_sem_espaco_morto(resultado):
    assert resultado["falhas"]["ficha"] == []


def test_valores_da_despesa_cabem_nos_quadrados_a_320_e_390(resultado):
    assert resultado["falhas"]["despesa_valores"] == []


# ---------- contraste do --cinza (R8): trava, sem browser ----------
# Lê os hex de Base.astro nos dois temas (claro: :root; escuro: o bloco
# prefers-color-scheme/data-tema) e calcula o contraste WCAG do --cinza sobre o --balcao
# (o --papel aponta para o --balcao). Trava AA a 16 px: ≥ 4,5:1.
import re

BASE = SITE / "src" / "layouts" / "Base.astro"
MINIMO_AA = 4.5


def _hex_para_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _luminancia(hex_):
    def canal(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(c) for c in _hex_para_rgb(hex_))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contraste(a, b):
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _tokens(bloco, nome):
    m = re.search(r"--%s:\s*(#[0-9a-fA-F]{6})" % re.escape(nome), bloco)
    assert m, "--%s não encontrado em Base.astro" % nome
    return m.group(1)


def _blocos_de_tema():
    texto = BASE.read_text(encoding="utf-8")
    # Claro: o :root (o primeiro, antes de qualquer [data-tema]). Escuro: o :root[data-tema="escuro"]
    # que o botão do cabeçalho força. O tema escuro do sistema (@media) tem os mesmos valores.
    claro = texto[texto.index(":root {"):texto.index(':root[data-tema="escuro"]')]
    escuro = texto[texto.index(':root[data-tema="escuro"]'):]
    escuro = escuro[:escuro.index("}")]
    return {"claro": claro, "escuro": escuro}


def test_contraste_do_cinza_e_aa_nos_dois_temas():
    blocos = _blocos_de_tema()
    resultados = {}
    for tema, bloco in blocos.items():
        cinza = _tokens(bloco, "cinza")
        balcao = _tokens(bloco, "balcao")
        resultados[tema] = round(_contraste(cinza, balcao), 3)
    falhas = [f"{t} {c}" for t, c in resultados.items() if c < MINIMO_AA]
    assert not falhas, "contraste do --cinza abaixo de 4,5:1: %s" % falhas
    assert resultados["claro"] >= MINIMO_AA and resultados["escuro"] >= MINIMO_AA
