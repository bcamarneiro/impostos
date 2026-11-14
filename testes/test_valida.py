"""Os testes do validador. São o portão do projecto: quem escreve conteúdo não lhes mexe.

Cada teste parte da ficha boa (`fixtures/ficha-boa.json`, um imposto inventado), muda uma coisa e
vê o que `valida.valida(caminho, regras)` devolve: uma lista de problemas, cada um no formato
`caminho: campo: problema`. Lista vazia quer dizer que passou.
"""
import copy
import json
import pathlib
import subprocess
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import valida  # noqa: E402

REGRAS = json.loads((RAIZ / "conteudo" / "regras.json").read_text(encoding="utf-8"))
BOA = json.loads((RAIZ / "testes" / "fixtures" / "ficha-boa.json").read_text(encoding="utf-8"))
NOME = "imposto-de-exemplo.json"


@pytest.fixture
def ficha():
    return copy.deepcopy(BOA)


def problemas(pasta, ficha, nome=NOME):
    caminho = pasta / nome
    caminho.write_text(json.dumps(ficha, ensure_ascii=False), encoding="utf-8")
    return valida.valida(caminho, REGRAS)


def frase(n):
    """Uma frase com exactamente n palavras."""
    return "Uma " + " ".join(["palavra"] * (n - 1)) + "."


def test_ficha_boa_passa(tmp_path, ficha):
    assert problemas(tmp_path, ficha) == []


def test_falta_campo_obrigatorio(tmp_path):
    for campo in ("de_onde_vem", "numeros", "destino", "quem_recebe", "nome_simples"):
        ficha = copy.deepcopy(BOA)
        del ficha[campo]
        assert any(campo in e for e in problemas(tmp_path, ficha)), campo

    ficha = copy.deepcopy(BOA)
    ficha["numeros"] = []
    assert any("numeros" in e for e in problemas(tmp_path, ficha))

    ficha = copy.deepcopy(BOA)
    ficha["quem_recebe"] = "governo"
    assert any("quem_recebe" in e for e in problemas(tmp_path, ficha))

    ficha = copy.deepcopy(BOA)
    del ficha["numeros"][0]["consultado"]
    assert any("consultado" in e for e in problemas(tmp_path, ficha))

    ficha = copy.deepcopy(BOA)
    ficha["numeros"][0]["consultado"] = "14/11/2026"
    assert any("consultado" in e for e in problemas(tmp_path, ficha))


def test_id_tem_de_ser_o_nome_do_ficheiro(tmp_path, ficha):
    assert any("id" in e for e in problemas(tmp_path, ficha, nome="outro-nome.json"))


def test_frase_comprida_falha(tmp_path, ficha):
    ficha["o_que_e"] = [frase(20)]
    assert problemas(tmp_path, ficha) == []
    ficha["o_que_e"] = [frase(21)]
    assert any("o_que_e" in e for e in problemas(tmp_path, ficha))


def test_ponto_e_virgula_e_dois_pontos_partem_frases(tmp_path, ficha):
    pedaco = " ".join(["palavra"] * 15)
    ficha["o_que_e"] = [f"Uma {pedaco}; uma {pedaco}: uma {pedaco}."]
    assert problemas(tmp_path, ficha) == []


def test_abreviaturas_nao_partem(tmp_path, ficha):
    # 21 palavras numa só frase. Se o ponto de «n.º» ou de «art.» a partisse, passava.
    ficha["o_que_e"] = ["Uma palavra do n.º 2 do art. 18.º " + " ".join(["palavra"] * 13) + "."]
    assert any("o_que_e" in e for e in problemas(tmp_path, ficha))


def test_mais_de_quatro_paragrafos_falha(tmp_path, ficha):
    ficha["para_que_serve"] = [frase(5)] * 5
    assert any("para_que_serve" in e for e in problemas(tmp_path, ficha))


def test_jargao_sem_glossario_falha(tmp_path, ficha):
    ficha["de_onde_vem"] = ["O patrão faz a retenção na fonte todos os meses."]
    assert any("retenção na fonte" in e for e in problemas(tmp_path, ficha))


def test_jargao_no_plural_falha(tmp_path, ficha):
    ficha["de_onde_vem"] = ["As Retenções na fonte são feitas pelo patrão."]
    assert any("de_onde_vem" in e for e in problemas(tmp_path, ficha))


def test_jargao_com_glossario_passa(tmp_path, ficha):
    # A entrada do glossário está no singular e o texto no plural: é o mesmo grupo.
    ficha["de_onde_vem"] = ["As retenções na fonte são feitas pelo patrão."]
    ficha["glossario"] = [
        {
            "termo": "retenção na fonte",
            "explicacao": "É o patrão a guardar parte do teu salário para a entregar ao Estado.",
        }
    ]
    assert problemas(tmp_path, ficha) == []


def test_palavra_de_opiniao_falha(tmp_path, ficha):
    ficha["o_que_e"] = ["É um imposto excessivo sobre as compras."]
    assert any("excessivo" in e for e in problemas(tmp_path, ficha))
    # «ajustado» tem «justa» lá dentro, mas não é a palavra «justa».
    ficha["o_que_e"] = ["O valor é ajustado todos os anos."]
    assert problemas(tmp_path, ficha) == []


def test_voce_falha(tmp_path, ficha):
    ficha["o_que_e"] = ["Você paga este imposto nas compras."]
    assert any("o_que_e" in e for e in problemas(tmp_path, ficha))


def test_numero_fora_dos_dominios_falha(tmp_path, ficha):
    for url in (
        "https://exemplo.com/taxas",
        "https://portaldasfinancas.gov.pt.exemplo.com/taxas",
        "https://exemplo.com/?fonte=portaldasfinancas.gov.pt",
    ):
        ficha["numeros"][0]["url"] = url
        assert any("url" in e for e in problemas(tmp_path, ficha)), url


def test_excepcao_com_motivo_passa(tmp_path, ficha):
    numero = ficha["numeros"][0]
    numero["url"] = "https://www.cm-exemplo.pt/taxas"
    numero["excepcao"] = True
    numero["motivo"] = "A taxa é fixada pela câmara e só está no sítio dela."
    assert problemas(tmp_path, ficha) == []
    del numero["motivo"]
    assert any("motivo" in e for e in problemas(tmp_path, ficha))


def test_citacao_tem_de_ter_o_valor(tmp_path, ficha):
    ficha["numeros"][0]["citacao"] = "A taxa normal aplica-se às restantes operações."
    assert any("citacao" in e for e in problemas(tmp_path, ficha))


def test_valor_aparece_em_formato_portugues_ou_ingles(tmp_path, ficha):
    casos = [
        (23.75, "A taxa é de 23,75 %.", True),
        (23.75, "The rate is 23.75%.", True),
        (1500, "O limite é de 1 500 euros.", True),
        (1500, "O limite é de 1 500 euros.", True),
        (1500, "O limite é de 1.500 €.", True),
        (1500, "O limite é de 1500 euros.", True),
        (23, "A taxa é de 123 %.", False),
        (23, "A taxa é de 23,75 %.", False),
        (23, "A taxa é de 2,3 %.", False),
    ]
    for valor, citacao, passa in casos:
        ficha["numeros"][0]["valor"] = valor
        ficha["numeros"][0]["citacao"] = citacao
        erros = [e for e in problemas(tmp_path, ficha) if "citacao" in e]
        assert (erros == []) is passa, (valor, citacao)


def test_ano_errado_falha(tmp_path, ficha):
    ficha["numeros"][0]["ano"] = 2025
    assert any("ano" in e for e in problemas(tmp_path, ficha))
    ficha["numeros"][0]["ano"] = 2026
    ficha["numeros"][0]["ambito"] = "ilhas"
    assert any("ambito" in e for e in problemas(tmp_path, ficha))


def test_calculado_precisa_de_conta_e_parcelas(tmp_path, ficha):
    ficha["numeros"].append(
        {
            "id": "exemplo-em-euros",
            "rotulo": "Imposto numa compra de 100 euros",
            "valor": 23,
            "unidade": "€",
            "ano": 2026,
            "ambito": "continente",
            "tipo": "calculado",
            "conta": "100 × 23 %",
            "parcelas": ["exemplo-taxa"],
        }
    )
    assert problemas(tmp_path, ficha) == []
    ficha["numeros"][-1]["parcelas"] = ["nao-existe"]
    assert any("parcelas" in e for e in problemas(tmp_path, ficha))
    ficha["numeros"][-1]["parcelas"] = ["exemplo-taxa"]
    del ficha["numeros"][-1]["conta"]
    assert any("conta" in e for e in problemas(tmp_path, ficha))


def test_destino_precisa_de_fonte(tmp_path, ficha):
    del ficha["destino"]["citacao"]
    assert any("destino" in e for e in problemas(tmp_path, ficha))
    outra = copy.deepcopy(BOA)
    outra["destino"]["url"] = "https://exemplo.com/lei"
    assert any("destino" in e for e in problemas(tmp_path, outra))


def test_json_invalido_nao_rebenta(tmp_path):
    caminho = tmp_path / "partido.json"
    caminho.write_text("{ isto não é json", encoding="utf-8")
    assert len(valida.valida(caminho, REGRAS)) == 1


def test_cli_ok_e_erro(tmp_path, ficha):
    programa = [sys.executable, str(RAIZ / "ferramentas" / "valida.py")]

    bom = tmp_path / NOME
    bom.write_text(json.dumps(ficha, ensure_ascii=False), encoding="utf-8")
    corrida = subprocess.run(programa + [str(bom)], capture_output=True, text=True)
    assert corrida.returncode == 0
    assert "OK 1 ficheiro(s)" in corrida.stdout

    del ficha["nome_simples"]
    (tmp_path / "mau").mkdir()
    mau = tmp_path / "mau" / NOME
    mau.write_text(json.dumps(ficha, ensure_ascii=False), encoding="utf-8")
    corrida = subprocess.run(programa + [str(mau)], capture_output=True, text=True)
    assert corrida.returncode == 1
    assert "nome_simples" in corrida.stdout


# ---------- o campo `exemplo` e os ficheiros de fontes ----------

EXEMPLO = {
    "texto": "Numa compra de 100 euros, pagas 23 euros de imposto.",
    "fonte": "Código de Exemplo, art. 18.º",
    "url": "https://info.portaldasfinancas.gov.pt/pt/exemplo-conta",
    "citacao": "O imposto é calculado sobre o preço de venda.",
}


def sem_caminho(erros, nome=NOME):
    """Tira o caminho (que tem o nome do teste) e fica só com `campo: problema`.
    Sem isto, `"exemplo" in e` passava por acaso: o nome do ficheiro tem «exemplo»."""
    return [e.split(nome + ": ", 1)[1] for e in erros]


def ficha_com_exemplo():
    f = copy.deepcopy(BOA)
    f["numeros"][0]["id"] = "taxa-a"  # o id da ficha boa tem «exemplo»: baralhava as asserções
    f["numeros"][0]["exemplo"] = copy.deepcopy(EXEMPLO)
    return f


def test_exemplo_completo_passa(tmp_path):
    ficha = ficha_com_exemplo()
    assert problemas(tmp_path, ficha) == []
    # Sem o campo, o número continua a passar: é opcional.
    del ficha["numeros"][0]["exemplo"]
    assert problemas(tmp_path, ficha) == []
    # E a citação do exemplo não tem de ter o valor do número (23).
    ficha = ficha_com_exemplo()
    assert "23" not in ficha["numeros"][0]["exemplo"]["citacao"]
    assert problemas(tmp_path, ficha) == []
    # Com excepção e motivo, como nos números.
    ficha["numeros"][0]["exemplo"]["url"] = "https://www.cm-exemplo.pt/taxas"
    ficha["numeros"][0]["exemplo"]["excepcao"] = True
    ficha["numeros"][0]["exemplo"]["motivo"] = "A conta vem no sítio da câmara."
    assert problemas(tmp_path, ficha) == []


def test_exemplo_sem_citacao_falha(tmp_path):
    assert problemas(tmp_path, ficha_com_exemplo()) == []
    for campo in ("citacao", "fonte"):
        ficha = ficha_com_exemplo()
        del ficha["numeros"][0]["exemplo"][campo]
        erros = sem_caminho(problemas(tmp_path, ficha))
        assert erros, campo
        assert any("exemplo" in e and campo in e for e in erros), (campo, erros)
    ficha = ficha_com_exemplo()
    ficha["numeros"][0]["exemplo"]["citacao"] = "   "
    assert any("exemplo" in e for e in sem_caminho(problemas(tmp_path, ficha)))


def test_exemplo_fora_dos_dominios_falha(tmp_path):
    assert problemas(tmp_path, ficha_com_exemplo()) == []
    ficha = ficha_com_exemplo()
    ficha["numeros"][0]["exemplo"]["url"] = "https://exemplo.com/x"
    erros = sem_caminho(problemas(tmp_path, ficha))
    assert any(e.startswith("numeros[0].exemplo") and "url" in e for e in erros), erros
    # O url do número, esse, continua bom: o problema é só o do exemplo.
    assert not any(e.startswith("numeros[0].url") for e in erros)


def test_exemplo_texto_segue_as_regras_de_linguagem(tmp_path):
    assert problemas(tmp_path, ficha_com_exemplo()) == []
    ficha = ficha_com_exemplo()
    ficha["numeros"][0]["exemplo"]["texto"] = "É um imposto excessivo sobre as compras."
    erros = sem_caminho(problemas(tmp_path, ficha))
    assert any("exemplo" in e and "excessivo" in e for e in erros), erros

    ficha = ficha_com_exemplo()
    ficha["numeros"][0]["exemplo"]["texto"] = frase(20)
    assert problemas(tmp_path, ficha) == []
    ficha["numeros"][0]["exemplo"]["texto"] = frase(21)
    erros = sem_caminho(problemas(tmp_path, ficha))
    assert any("exemplo" in e and "21 palavras" in e for e in erros), erros


def ficheiro_de_fontes():
    f = copy.deepcopy(BOA)
    return {
        "tipo": "fontes",
        "id": f["id"],
        "numeros": f["numeros"],
        "destino": f["destino"],
    }


def test_ficheiro_de_fontes_passa(tmp_path):
    fontes = ficheiro_de_fontes()
    assert set(fontes) == {"tipo", "id", "numeros", "destino"}
    assert problemas(tmp_path, fontes) == []
    # O id é o nome do ficheiro, como na ficha.
    assert any("id" in e for e in sem_caminho(problemas(tmp_path, fontes, nome="outro-nome.json"), "outro-nome.json"))
    # Os números seguem as regras da ficha: citação sem o valor, ou url fora dos domínios.
    fontes["numeros"][0]["citacao"] = "A taxa normal aplica-se às restantes operações."
    assert any(e.startswith("numeros[0].citacao") for e in sem_caminho(problemas(tmp_path, fontes)))
    fontes = ficheiro_de_fontes()
    fontes["destino"]["url"] = "https://exemplo.com/lei"
    assert any(e.startswith("destino.url") for e in sem_caminho(problemas(tmp_path, fontes)))


def test_ficheiro_de_fontes_sem_destino_falha(tmp_path):
    assert problemas(tmp_path, ficheiro_de_fontes()) == []
    fontes = ficheiro_de_fontes()
    del fontes["destino"]
    erros = sem_caminho(problemas(tmp_path, fontes))
    assert any(e.startswith("destino") for e in erros), erros
    # E também falta `numeros`.
    fontes = ficheiro_de_fontes()
    del fontes["numeros"]
    erros = sem_caminho(problemas(tmp_path, fontes))
    assert any(e.startswith("numeros") for e in erros), erros
