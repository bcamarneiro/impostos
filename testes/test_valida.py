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
    ficha["numeros"][0]["ano"] = 2027                  # só os do ISP e do CO2 podem já ser de 2027
    assert any("ano" in e for e in problemas(tmp_path, ficha))
    ficha["numeros"][0]["id"] = "isp-exemplo"
    assert not any(".ano" in e for e in problemas(tmp_path, ficha))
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


def test_ficheiro_de_fontes_sem_destino_passa_e_sem_numeros_falha(tmp_path):
    assert problemas(tmp_path, ficheiro_de_fontes()) == []
    # O `destino` é opcional (a escada e a despesa não o têm): sem ele, passa.
    fontes = ficheiro_de_fontes()
    del fontes["destino"]
    assert problemas(tmp_path, fontes) == []
    # E falta `numeros`: esse continua a ser obrigatório.
    fontes = ficheiro_de_fontes()
    del fontes["numeros"]
    erros = sem_caminho(problemas(tmp_path, fontes))
    assert any(e.startswith("numeros") for e in erros), erros


# ---------- zeros à direita, tamanho da citação, citação em lista, `apoio` ----------

def erros_de(tmp_path, ficha, prefixo):
    """Os problemas (sem o caminho) que começam pelo campo `prefixo`."""
    return [e for e in sem_caminho(problemas(tmp_path, ficha)) if e.startswith(prefixo)]


def com_tamanho(base, n):
    """Um texto com exactamente n caracteres, que começa por `base`."""
    assert len(base) <= n
    return base + "a" * (n - len(base))


def entrada_de_apoio():
    return {
        "sobre": "A frase sobre o destino da receita.",
        "fonte": "Lei de Exemplo, art. 2.º",
        "url": "https://diariodarepublica.pt/dr/exemplo-apoio",
        "citacao": "A receita vai para o orçamento do Estado.",
    }


def test_zeros_a_direita_na_citacao_contam(tmp_path, ficha):
    casos = [
        (12.5, "A taxa é de 12,50 %.", True),
        (12.5, "A taxa é de 12.50 %.", True),
        (12.5, "A taxa é de 12,5 %.", True),
        (13, "A taxa é de 13,00 %.", True),
        (13, "A taxa é de 13 %.", True),
        (1500, "O limite é de 1 500,00 euros.", True),
        (13, "A taxa é de 13,05 %.", False),
        (12.5, "A taxa é de 12,55 %.", False),
        (23, "A taxa é de 23,75 %.", False),
    ]
    for valor, citacao, passa in casos:
        ficha["numeros"][0]["valor"] = valor
        ficha["numeros"][0]["citacao"] = citacao
        erros = [e for e in sem_caminho(problemas(tmp_path, ficha)) if "citacao" in e]
        assert (erros == []) is passa, f"valor {valor} em «{citacao}»: devia {'passar' if passa else 'falhar'}, deu {erros}"


def test_citacao_comprida_falha(tmp_path, ficha):
    maximo = REGRAS["max_caracteres_citacao"]
    assert maximo == 300
    # No número: a citação continua a ter o valor (23), só muda o tamanho.
    base = "A taxa do imposto é de 23 %. "
    ficha["numeros"][0]["citacao"] = com_tamanho(base, maximo)
    assert len(ficha["numeros"][0]["citacao"]) == 300
    assert problemas(tmp_path, ficha) == []
    ficha["numeros"][0]["citacao"] = com_tamanho(base, maximo + 1)
    erros = erros_de(tmp_path, ficha, "numeros[0].citacao")
    assert len(erros) == 1, erros
    # A falha é do tamanho e só dele: o valor lá está.
    assert "não contém o valor" not in erros[0], erros

    # No destino.
    ficha = copy.deepcopy(BOA)
    ficha["destino"]["citacao"] = com_tamanho("A receita é geral. ", maximo)
    assert problemas(tmp_path, ficha) == []
    ficha["destino"]["citacao"] = com_tamanho("A receita é geral. ", maximo + 1)
    assert len(erros_de(tmp_path, ficha, "destino.citacao")) == 1

    # No exemplo.
    ficha = ficha_com_exemplo()
    ficha["numeros"][0]["exemplo"]["citacao"] = com_tamanho("O imposto é calculado. ", maximo)
    assert problemas(tmp_path, ficha) == []
    ficha["numeros"][0]["exemplo"]["citacao"] = com_tamanho("O imposto é calculado. ", maximo + 1)
    assert len(erros_de(tmp_path, ficha, "numeros[0].exemplo.citacao")) == 1

    # No apoio.
    ficha = copy.deepcopy(BOA)
    ficha["apoio"] = [entrada_de_apoio()]
    ficha["apoio"][0]["citacao"] = com_tamanho("A receita é do Estado. ", maximo)
    assert problemas(tmp_path, ficha) == []
    ficha["apoio"][0]["citacao"] = com_tamanho("A receita é do Estado. ", maximo + 1)
    assert len(erros_de(tmp_path, ficha, "apoio[0].citacao")) == 1


def test_citacao_pode_ser_lista(tmp_path, ficha):
    # O valor (23) está num dos dois textos.
    ficha["numeros"][0]["citacao"] = ["O imposto aplica-se às compras.", "A taxa do imposto é de 23 %."]
    assert problemas(tmp_path, ficha) == []
    ficha["numeros"][0]["citacao"] = ["A taxa do imposto é de 23 %.", "O imposto aplica-se às compras."]
    assert problemas(tmp_path, ficha) == []
    # Nenhum tem o valor.
    ficha["numeros"][0]["citacao"] = ["O imposto aplica-se às compras.", "A taxa normal é a mais alta."]
    assert len(erros_de(tmp_path, ficha, "numeros[0].citacao")) >= 1
    # Lista vazia.
    ficha["numeros"][0]["citacao"] = []
    assert len(erros_de(tmp_path, ficha, "numeros[0].citacao")) >= 1
    # Cada texto não vazio e dentro do tamanho.
    ficha["numeros"][0]["citacao"] = ["A taxa do imposto é de 23 %.", "   "]
    assert len(erros_de(tmp_path, ficha, "numeros[0].citacao")) >= 1
    ficha["numeros"][0]["citacao"] = [
        "A taxa do imposto é de 23 %.",
        com_tamanho("Outra frase. ", REGRAS["max_caracteres_citacao"] + 1),
    ]
    assert len(erros_de(tmp_path, ficha, "numeros[0].citacao")) >= 1
    # No destino, em lista, passa.
    ficha = copy.deepcopy(BOA)
    ficha["destino"]["citacao"] = ["A receita do imposto", "constitui receita geral do Estado."]
    assert problemas(tmp_path, ficha) == []
    ficha["destino"]["citacao"] = []
    assert len(erros_de(tmp_path, ficha, "destino.citacao")) >= 1


def test_apoio_obrigatorio_na_ficha(tmp_path, ficha):
    assert ficha["apoio"] == []
    assert problemas(tmp_path, ficha) == []
    del ficha["apoio"]
    erros = sem_caminho(problemas(tmp_path, ficha))
    assert any(e.startswith("apoio") for e in erros), erros
    # Um ficheiro de fontes não precisa dele.
    fontes = ficheiro_de_fontes()
    assert "apoio" not in fontes
    assert problemas(tmp_path, fontes) == []


def test_apoio_completo_passa(tmp_path, ficha):
    ficha["apoio"] = [entrada_de_apoio()]
    assert problemas(tmp_path, ficha) == []
    # `sobre` é uma nota interna: não segue as regras de linguagem.
    ficha["apoio"][0]["sobre"] = "A frase em que se diz que o imposto é excessivo " + " ".join(["palavra"] * 25) + "."
    assert problemas(tmp_path, ficha) == []
    # A citação não precisa de ter valor nenhum, e pode ser uma lista.
    ficha["apoio"][0]["citacao"] = ["A receita vai para o orçamento", "geral do Estado."]
    assert problemas(tmp_path, ficha) == []
    # Várias entradas, uma delas com excepção e motivo.
    ficha["apoio"].append(
        {
            "sobre": "A frase sobre a taxa da câmara.",
            "fonte": "Regulamento da câmara",
            "url": "https://www.cm-exemplo.pt/regulamento",
            "excepcao": True,
            "motivo": "O regulamento só está no sítio da câmara.",
            "citacao": "A taxa é fixada pela câmara.",
        }
    )
    assert problemas(tmp_path, ficha) == []


def test_apoio_incompleto_ou_fora_dos_dominios_falha(tmp_path, ficha):
    ficha["apoio"] = [entrada_de_apoio()]
    assert problemas(tmp_path, ficha) == []
    for campo in ("fonte", "sobre", "citacao", "url"):
        mau = copy.deepcopy(ficha)
        del mau["apoio"][0][campo]
        erros = erros_de(tmp_path, mau, f"apoio[0].{campo}")
        assert erros, (campo, sem_caminho(problemas(tmp_path, mau)))
    mau = copy.deepcopy(ficha)
    mau["apoio"][0]["sobre"] = "   "
    assert erros_de(tmp_path, mau, "apoio[0].sobre")
    mau = copy.deepcopy(ficha)
    mau["apoio"][0]["url"] = "https://exemplo.com/x"
    erros = erros_de(tmp_path, mau, "apoio[0].url")
    assert erros, sem_caminho(problemas(tmp_path, mau))
    # Excepção sem motivo.
    mau = copy.deepcopy(ficha)
    mau["apoio"][0]["url"] = "https://www.cm-exemplo.pt/x"
    mau["apoio"][0]["excepcao"] = True
    assert erros_de(tmp_path, mau, "apoio[0].motivo")
    # O índice conta: a segunda entrada má não se confunde com a primeira.
    mau = copy.deepcopy(ficha)
    mau["apoio"].append(entrada_de_apoio())
    mau["apoio"][1]["url"] = "https://exemplo.com/x"
    erros = sem_caminho(problemas(tmp_path, mau))
    assert any(e.startswith("apoio[1].url") for e in erros), erros
    assert not any(e.startswith("apoio[0]") for e in erros), erros


# ---------- os tipos dia, escada, despesa e página ----------

def oficial(id_, valor, unidade="%"):
    """Um número oficial bom (parte do da ficha boa)."""
    n = copy.deepcopy(BOA["numeros"][0])
    n.update(id=id_, rotulo=f"Número {id_}", valor=valor, unidade=unidade,
             citacao=f"O valor é de {valor} {unidade}.")
    return n


def calculado(id_, valor, parcelas):
    return {
        "id": id_, "rotulo": f"Conta {id_}", "valor": valor, "unidade": "euros", "ano": 2026,
        "ambito": "continente", "tipo": "calculado", "conta": "Uma conta de exemplo.",
        "parcelas": parcelas,
    }


def dia_bom():
    return {
        "tipo": "dia",
        "id": "dia",
        "titulo": "Um dia cheio de impostos",
        "texto": ["Acordas, almoças e voltas para casa."],
        "momentos": [
            {
                "id": "almoco",
                "quando": "À hora do almoço",
                "texto": ["Pagas o almoço e levas imposto."],
                "impostos": ["imposto-de-exemplo"],
                "exemplo": {"ficha": "imposto-de-exemplo", "numero": "exemplo-taxa"},
            },
            {
                "id": "jantar",
                "quando": "À noite",
                "texto": ["Jantas fora."],
                "impostos": ["outro-imposto"],
            },
        ],
    }


def erros_do_dia(pasta, dia, nome="dia.json"):
    """Escreve duas fichas boas em `impostos/` e o dia ao lado delas; devolve os problemas
    do dia sem o caminho. O validador resolve os `impostos` pela pasta ao lado do ficheiro."""
    (pasta / "impostos").mkdir(exist_ok=True)
    for id_, numero in (("imposto-de-exemplo", "exemplo-taxa"), ("outro-imposto", "outro-taxa")):
        f = copy.deepcopy(BOA)
        f["id"] = id_
        f["numeros"][0]["id"] = numero
        (pasta / "impostos" / f"{id_}.json").write_text(json.dumps(f, ensure_ascii=False), encoding="utf-8")
    return sem_caminho(problemas(pasta, dia, nome), nome)


def test_dia_bom_passa(tmp_path):
    assert erros_do_dia(tmp_path, dia_bom()) == []
    # O `exemplo` é opcional; `titulo` e `quando` são rótulos: não têm limite de frase.
    dia = dia_bom()
    del dia["momentos"][0]["exemplo"]
    dia["titulo"] = frase(30)
    dia["momentos"][0]["quando"] = frase(30)
    assert erros_do_dia(tmp_path, dia) == []


def test_dia_imposto_sem_ficheiro_falha(tmp_path):
    dia = dia_bom()
    dia["momentos"][1]["impostos"] = ["outro-imposto", "imposto-que-nao-existe"]
    erros = erros_do_dia(tmp_path, dia)
    assert any(e.startswith("momentos[1].impostos") for e in erros), erros
    assert not any(e.startswith("momentos[0]") for e in erros), erros


def test_dia_exemplo_com_numero_que_nao_esta_na_ficha_falha(tmp_path):
    dia = dia_bom()
    dia["momentos"][0]["exemplo"]["numero"] = "numero-que-nao-existe"
    erros = erros_do_dia(tmp_path, dia)
    assert any(e.startswith("momentos[0].exemplo.numero") for e in erros), erros
    # Um número de OUTRA ficha também não serve: tem de ser da ficha do exemplo.
    dia = dia_bom()
    dia["momentos"][0]["exemplo"]["numero"] = "outro-taxa"
    erros = erros_do_dia(tmp_path, dia)
    assert any(e.startswith("momentos[0].exemplo.numero") for e in erros), erros


def test_dia_exemplo_com_ficha_que_nao_e_do_momento_falha(tmp_path):
    # `outro-imposto` existe em `impostos/`, mas não é um dos impostos do momento 0.
    dia = dia_bom()
    dia["momentos"][0]["exemplo"] = {"ficha": "outro-imposto", "numero": "outro-taxa"}
    erros = erros_do_dia(tmp_path, dia)
    assert any(e.startswith("momentos[0].exemplo.ficha") for e in erros), erros
    assert not any(e.startswith("momentos[1]") for e in erros), erros


def test_dia_texto_do_momento_segue_as_regras_de_linguagem(tmp_path):
    assert erros_do_dia(tmp_path, dia_bom()) == []
    dia = dia_bom()
    dia["momentos"][1]["texto"] = [frase(20)]
    assert erros_do_dia(tmp_path, dia) == []
    dia["momentos"][1]["texto"] = [frase(21)]
    erros = erros_do_dia(tmp_path, dia)
    assert any(e.startswith("momentos[1].texto") and "21 palavras" in e for e in erros), erros
    dia = dia_bom()
    dia["momentos"][0]["texto"] = ["É um imposto excessivo sobre o almoço."]
    erros = erros_do_dia(tmp_path, dia)
    assert any(e.startswith("momentos[0].texto") and "excessivo" in e for e in erros), erros


def test_dia_falta_de_obrigatorio_falha(tmp_path):
    for campo in ("titulo", "texto", "momentos"):
        dia = dia_bom()
        del dia[campo]
        erros = erros_do_dia(tmp_path, dia)
        assert any(e.startswith(campo) for e in erros), (campo, erros)
    dia = dia_bom()
    dia["momentos"] = []
    assert any(e.startswith("momentos") for e in erros_do_dia(tmp_path, dia))
    for campo in ("id", "quando", "texto", "impostos"):
        dia = dia_bom()
        del dia["momentos"][0][campo]
        erros = erros_do_dia(tmp_path, dia)
        assert any(e.startswith(f"momentos[0].{campo}") for e in erros), (campo, erros)
    dia = dia_bom()
    dia["momentos"][0]["impostos"] = []
    assert any(e.startswith("momentos[0].impostos") for e in erros_do_dia(tmp_path, dia))
    # O id do momento é único no ficheiro, e o do dia é o nome do ficheiro.
    dia = dia_bom()
    dia["momentos"][1]["id"] = "almoco"
    assert any(e.startswith("momentos[1].id") for e in erros_do_dia(tmp_path, dia))
    erros = erros_do_dia(tmp_path, dia_bom(), nome="outro-dia.json")
    assert any(e.startswith("id") for e in erros), erros


def escada_boa():
    return {
        "tipo": "escada",
        "id": "escada",
        "titulo": "A escada do salário",
        "texto": ["Vês o que fica de um salário, degrau a degrau."],
        "numeros": [oficial("salario-a", 1000, "euros"), oficial("taxa-a", 11)],
        "casos": [
            {
                "id": "caso-a",
                "rotulo": "Quem ganha 1000 euros",
                "salario": "salario-a",
                "degraus": [
                    oficial("degrau-a", 110, "euros"),
                    calculado("degrau-b", 890, ["salario-a", "degrau-a"]),
                ],
            },
        ],
    }


def erros_da_escada(pasta, escada, nome="escada.json"):
    return sem_caminho(problemas(pasta, escada, nome), nome)


def test_escada_boa_passa(tmp_path):
    # Os numeros oficiais, e um caso com um degrau oficial e outro calculado que usa o primeiro.
    assert erros_da_escada(tmp_path, escada_boa()) == []
    # `rotulo` e `titulo` são rótulos: sem limite de frase.
    escada = escada_boa()
    escada["titulo"] = frase(30)
    escada["casos"][0]["rotulo"] = frase(30)
    assert erros_da_escada(tmp_path, escada) == []
    # Uma parcela pode ser um id dos `numeros`, ou um degrau (de qualquer caso).
    escada["casos"][0]["degraus"][1]["parcelas"] = ["taxa-a", "degrau-a"]
    assert erros_da_escada(tmp_path, escada) == []


def test_escada_degrau_segue_as_regras_dos_numeros(tmp_path):
    escada = escada_boa()
    del escada["casos"][0]["degraus"][0]["citacao"]
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[0].degraus[0].citacao") for e in erros), erros

    escada = escada_boa()
    escada["casos"][0]["degraus"][0]["citacao"] = "O valor é de outra coisa."
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[0].degraus[0].citacao") for e in erros), erros

    escada = escada_boa()
    escada["casos"][0]["degraus"][0]["url"] = "https://exemplo.com/x"
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[0].degraus[0].url") for e in erros), erros

    escada = escada_boa()
    escada["casos"][0]["degraus"][1]["parcelas"] = ["salario-a", "degrau-que-nao-existe"]
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[0].degraus[1].parcelas") for e in erros), erros
    assert not any(e.startswith("casos[0].degraus[0]") for e in erros), erros


def test_escada_salario_que_nao_existe_falha(tmp_path):
    escada = escada_boa()
    escada["casos"][0]["salario"] = "salario-que-nao-existe"
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[0].salario") for e in erros), erros
    escada = escada_boa()
    del escada["casos"][0]["salario"]
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[0].salario") for e in erros), erros


def test_escada_sem_casos_ou_sem_degraus_falha(tmp_path):
    escada = escada_boa()
    escada["casos"] = []
    assert any(e.startswith("casos") for e in erros_da_escada(tmp_path, escada))
    escada = escada_boa()
    escada["casos"][0]["degraus"] = []
    assert any(e.startswith("casos[0].degraus") for e in erros_da_escada(tmp_path, escada))
    for campo in ("titulo", "texto", "numeros", "casos"):
        escada = escada_boa()
        del escada[campo]
        erros = erros_da_escada(tmp_path, escada)
        assert any(e.startswith(campo) for e in erros), (campo, erros)
    escada = escada_boa()
    escada["numeros"] = []
    assert any(e.startswith("numeros") for e in erros_da_escada(tmp_path, escada))


def test_escada_id_repetido_falha(tmp_path):
    # Dois casos com o mesmo id.
    escada = escada_boa()
    outro = copy.deepcopy(escada["casos"][0])
    outro["degraus"] = [oficial("degrau-c", 5)]
    escada["casos"].append(outro)
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[1].id") for e in erros), erros
    # Um caso com o id de um dos `numeros`.
    escada = escada_boa()
    escada["casos"][0]["id"] = "taxa-a"
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[0].id") for e in erros), erros
    # Um degrau com o id de um dos `numeros`.
    escada = escada_boa()
    escada["casos"][0]["degraus"][0]["id"] = "taxa-a"
    erros = erros_da_escada(tmp_path, escada)
    assert any(e.startswith("casos[0].degraus[0].id") for e in erros), erros


def despesa_boa():
    return {
        "tipo": "despesa",
        "id": "despesa",
        "titulo": "Para onde vai o dinheiro",
        "texto": ["O Estado gasta o dinheiro em muitas coisas."],
        "numeros": [oficial("saude-total", 15, "%")],
    }


def erros_da_despesa(pasta, despesa, nome="despesa.json"):
    return sem_caminho(problemas(pasta, despesa, nome), nome)


def test_despesa_boa_passa_com_e_sem_apoio(tmp_path):
    despesa = despesa_boa()
    assert erros_da_despesa(tmp_path, despesa) == []
    despesa["apoio"] = [entrada_de_apoio()]
    assert erros_da_despesa(tmp_path, despesa) == []
    # O `apoio` tem as regras de sempre.
    despesa["apoio"][0]["url"] = "https://exemplo.com/x"
    erros = erros_da_despesa(tmp_path, despesa)
    assert any(e.startswith("apoio[0].url") for e in erros), erros


def test_despesa_sem_numeros_falha(tmp_path):
    despesa = despesa_boa()
    despesa["numeros"] = []
    assert any(e.startswith("numeros") for e in erros_da_despesa(tmp_path, despesa))
    for campo in ("titulo", "texto", "numeros"):
        despesa = despesa_boa()
        del despesa[campo]
        erros = erros_da_despesa(tmp_path, despesa)
        assert any(e.startswith(campo) for e in erros), (campo, erros)


def pagina_boa():
    return {
        "tipo": "pagina",
        "id": "sobre",
        "titulo": "Sobre este site",
        "texto": ["Este site explica os impostos em palavras simples."],
    }


def erros_da_pagina(pasta, pagina, nome="sobre.json"):
    return sem_caminho(problemas(pasta, pagina, nome), nome)


def test_pagina_boa_passa(tmp_path):
    pagina = pagina_boa()
    assert erros_da_pagina(tmp_path, pagina) == []
    pagina["apoio"] = [entrada_de_apoio()]
    assert erros_da_pagina(tmp_path, pagina) == []


def test_pagina_com_palavra_de_opiniao_falha(tmp_path):
    assert erros_da_pagina(tmp_path, pagina_boa()) == []
    pagina = pagina_boa()
    pagina["texto"] = ["Este imposto é um roubo."]
    erros = erros_da_pagina(tmp_path, pagina)
    assert any(e.startswith("texto") and "roubo" in e for e in erros), erros
    pagina = pagina_boa()
    pagina["texto"] = [frase(21)]
    erros = erros_da_pagina(tmp_path, pagina)
    assert any(e.startswith("texto") and "21 palavras" in e for e in erros), erros


def test_pagina_sem_titulo_falha(tmp_path):
    for campo in ("titulo", "texto"):
        pagina = pagina_boa()
        del pagina[campo]
        erros = erros_da_pagina(tmp_path, pagina)
        assert any(e.startswith(campo) for e in erros), (campo, erros)
    erros = sem_caminho(problemas(tmp_path, pagina_boa(), "outro.json"), "outro.json")
    assert any(e.startswith("id") for e in erros), erros


# ---------- o tipo soma ----------

def soma_boa():
    return {
        "tipo": "soma",
        "id": "soma",
        "titulo": "Quanto pagas ao todo",
        "texto": ["Juntas o que pagas em cada imposto."],
        "numeros": [
            oficial("taxa-s", 10),
            calculado("total-s", 110, ["taxa-s", "escada:degrau-a"]),
        ],
    }


def erros_da_soma(pasta, soma, escada=True, nome="soma.json"):
    """Escreve a soma e, ao lado dela, a escada boa (se `escada`); devolve os problemas
    sem o caminho. O validador resolve a `escada:` pela pasta ao lado do ficheiro."""
    ao_lado = pasta / "escada.json"
    if escada:
        ao_lado.write_text(json.dumps(escada_boa(), ensure_ascii=False), encoding="utf-8")
    elif ao_lado.exists():
        ao_lado.unlink()
    return sem_caminho(problemas(pasta, soma, nome), nome)


def test_soma_boa_passa(tmp_path):
    # Um calculado que mistura um id local e um degrau da escada.
    assert erros_da_soma(tmp_path, soma_boa()) == []
    # O `apoio` é opcional e tem as regras de sempre.
    soma = soma_boa()
    soma["apoio"] = [entrada_de_apoio()]
    assert erros_da_soma(tmp_path, soma) == []
    soma["apoio"][0]["url"] = "https://exemplo.com/x"
    erros = erros_da_soma(tmp_path, soma)
    assert any(e.startswith("apoio[0].url") for e in erros), erros
    # `titulo` é um rótulo: sem limite de frase.
    soma = soma_boa()
    soma["titulo"] = frase(30)
    assert erros_da_soma(tmp_path, soma) == []


def test_soma_parcela_da_escada_que_nao_existe_falha(tmp_path):
    soma = soma_boa()
    soma["numeros"][1]["parcelas"] = ["taxa-s", "escada:degrau-que-nao-existe"]
    erros = erros_da_soma(tmp_path, soma)
    assert any(e.startswith("numeros[1].parcelas") and "degrau-que-nao-existe" in e for e in erros), erros
    assert not any(e.startswith("numeros[0]") for e in erros), erros
    # Sem o prefixo, um id da escada não é um id desta soma.
    soma = soma_boa()
    soma["numeros"][1]["parcelas"] = ["taxa-s", "degrau-a"]
    erros = erros_da_soma(tmp_path, soma)
    assert any(e.startswith("numeros[1].parcelas") for e in erros), erros


def test_soma_parcela_da_escada_sem_escada_ao_lado_falha(tmp_path):
    erros = erros_da_soma(tmp_path, soma_boa(), escada=False)
    assert any(e.startswith("numeros[1].parcelas") for e in erros), erros
    assert not any(e.startswith("numeros[0]") for e in erros), erros


def test_soma_parcela_com_id_de_degrau_ou_de_numero_da_escada_passa(tmp_path):
    # `degrau-b` é um degrau calculado do caso; `salario-a` e `taxa-a` são `numeros` da escada.
    valores = {"degrau-a": 110, "degrau-b": 890, "salario-a": 1000, "taxa-a": 11}
    for id_ in ("degrau-a", "degrau-b", "salario-a", "taxa-a"):
        soma = soma_boa()
        soma["numeros"][1]["valor"] = valores[id_]
        soma["numeros"][1]["parcelas"] = ["taxa-s", f"escada:{id_}"]
        assert erros_da_soma(tmp_path, soma) == [], id_


def test_soma_so_com_parcelas_locais_passa_sem_escada(tmp_path):
    soma = soma_boa()
    soma["numeros"][1]["parcelas"] = ["taxa-s"]
    assert erros_da_soma(tmp_path, soma) == []
    assert erros_da_soma(tmp_path, soma, escada=False) == []
    # Um id local que não existe continua a falhar.
    soma["numeros"][1]["parcelas"] = ["taxa-s", "id-que-nao-existe"]
    erros = erros_da_soma(tmp_path, soma, escada=False)
    assert any(e.startswith("numeros[1].parcelas") for e in erros), erros


def test_soma_sem_numeros_ou_sem_obrigatorios_falha(tmp_path):
    soma = soma_boa()
    soma["numeros"] = []
    assert any(e.startswith("numeros") for e in erros_da_soma(tmp_path, soma))
    for campo in ("titulo", "texto", "numeros"):
        soma = soma_boa()
        del soma[campo]
        erros = erros_da_soma(tmp_path, soma)
        assert any(e.startswith(campo) for e in erros), (campo, erros)
    # O id da soma é o nome do ficheiro.
    erros = erros_da_soma(tmp_path, soma_boa(), nome="outra-soma.json")
    assert any(e.startswith("id") for e in erros), erros


def test_soma_texto_segue_as_regras_de_linguagem(tmp_path):
    soma = soma_boa()
    soma["texto"] = [frase(20)]
    assert erros_da_soma(tmp_path, soma) == []
    soma["texto"] = [frase(21)]
    erros = erros_da_soma(tmp_path, soma)
    assert any(e.startswith("texto") and "21 palavras" in e for e in erros), erros
    soma = soma_boa()
    soma["texto"] = ["Este imposto é um roubo."]
    erros = erros_da_soma(tmp_path, soma)
    assert any(e.startswith("texto") and "roubo" in e for e in erros), erros


def test_soma_numero_segue_as_regras_dos_numeros(tmp_path):
    soma = soma_boa()
    soma["numeros"][0]["url"] = "https://exemplo.com/x"
    erros = erros_da_soma(tmp_path, soma)
    assert any(e.startswith("numeros[0].url") for e in erros), erros
    assert not any(e.startswith("numeros[1]") for e in erros), erros


# ---------- o tipo soma: o confronto com a escada ----------
# O `valor` de um `calculado` é a soma dos valores dos degraus `escada:<id>` das `parcelas`
# (tolerância de 0,005). Na `escada_boa()`: degrau-a = 110, degrau-b = 890, salario-a = 1000,
# taxa-a = 11. As parcelas locais (como `taxa-s`) não entram na conta.

def nao_batem(erros):
    return [e for e in erros if "não bate com a escada" in e]


def soma_com(valor, parcelas):
    soma = soma_boa()
    soma["numeros"][1]["valor"] = valor
    soma["numeros"][1]["parcelas"] = parcelas
    return soma


def test_soma_valor_que_bate_com_a_escada_passa(tmp_path):
    assert erros_da_soma(tmp_path, soma_com(110, ["escada:degrau-a"])) == []
    # Com vários degraus, soma-se tudo: 110 + 890.
    assert erros_da_soma(tmp_path, soma_com(1000, ["escada:degrau-a", "escada:degrau-b"])) == []
    # Os `numeros` da escada também são degraus apontáveis: 1000 + 11.
    assert erros_da_soma(tmp_path, soma_com(1011, ["escada:salario-a", "escada:taxa-a"])) == []


def test_soma_valor_que_nao_bate_com_a_escada_falha(tmp_path):
    erros = erros_da_soma(tmp_path, soma_com(111, ["escada:degrau-a"]))
    assert any(e.startswith("numeros[1].valor") and "não bate com a escada" in e for e in erros), erros
    # O erro diz os dois valores, o do número e o da escada.
    assert any("111" in e and "110" in e for e in nao_batem(erros)), erros
    # O número oficial ao lado não tem nada a ver com isto.
    assert not any(e.startswith("numeros[0]") for e in erros), erros


def test_soma_com_varios_degraus_falha_se_a_conta_nao_fecha(tmp_path):
    # 110 + 890 = 1000, não 999 nem 1001.
    for valor in (999, 1001, 110, 890):
        erros = erros_da_soma(tmp_path, soma_com(valor, ["escada:degrau-a", "escada:degrau-b"]))
        assert any(e.startswith("numeros[1].valor") for e in nao_batem(erros)), (valor, erros)


def test_soma_confronto_tem_tolerancia_de_meio_cêntimo(tmp_path):
    # Dentro de 0,005 passa, para um lado e para o outro.
    for valor in (110.004, 109.996, 110.0):
        erros = erros_da_soma(tmp_path, soma_com(valor, ["escada:degrau-a"]))
        assert nao_batem(erros) == [], (valor, erros)
    # Acima de 0,005 falha, para um lado e para o outro.
    for valor in (110.01, 109.99, 110.006):
        erros = erros_da_soma(tmp_path, soma_com(valor, ["escada:degrau-a"]))
        assert any(e.startswith("numeros[1].valor") for e in nao_batem(erros)), (valor, erros)


def test_soma_parcelas_locais_ficam_fora_da_conta(tmp_path):
    # `taxa-s` vale 10, mas não conta: 10 + 110 não é 120.
    parcelas = ["taxa-s", "escada:degrau-a"]
    assert erros_da_soma(tmp_path, soma_com(110, parcelas)) == []
    erros = erros_da_soma(tmp_path, soma_com(120, parcelas))
    assert any(e.startswith("numeros[1].valor") for e in nao_batem(erros)), erros


def test_soma_so_os_calculados_com_parcelas_da_escada_entram(tmp_path):
    # Só parcelas locais: não há degraus para confrontar, o valor não se confere.
    erros = erros_da_soma(tmp_path, soma_com(999, ["taxa-s"]))
    assert nao_batem(erros) == [], erros
    # Um número oficial não tem parcelas nem confronto, seja qual for o valor.
    soma = soma_boa()
    soma["numeros"][0]["valor"] = 999
    soma["numeros"][0]["citacao"] = "O valor é de 999 %."
    assert nao_batem(erros_da_soma(tmp_path, soma)) == []
    # Um número oficial com `parcelas` por engano também não é conferido pela soma.
    soma = soma_boa()
    soma["numeros"][0]["parcelas"] = ["escada:degrau-a"]
    soma["numeros"][0]["valor"] = 999
    assert nao_batem(erros_da_soma(tmp_path, soma)) == []


def test_soma_a_conta_em_texto_nao_se_valida(tmp_path):
    soma = soma_com(110, ["escada:degrau-a"])
    soma["numeros"][1]["conta"] = "Isto não é uma conta que bata com nada: 1 + 1 = 3."
    assert erros_da_soma(tmp_path, soma) == []


def test_soma_o_erro_aponta_o_numero_certo(tmp_path):
    # Dois calculados: o primeiro bate, o segundo não; o erro é só do segundo.
    soma = soma_boa()
    soma["numeros"].append(calculado("outro-s", 1000, ["escada:degrau-a", "escada:degrau-b"]))
    soma["numeros"][1]["valor"] = 110
    soma["numeros"][2]["valor"] = 900
    erros = erros_da_soma(tmp_path, soma)
    assert any(e.startswith("numeros[2].valor") for e in nao_batem(erros)), erros
    assert not any(e.startswith("numeros[1]") for e in erros), erros
    # E ao contrário.
    soma["numeros"][1]["valor"] = 100
    soma["numeros"][2]["valor"] = 1000
    erros = erros_da_soma(tmp_path, soma)
    assert any(e.startswith("numeros[1].valor") for e in nao_batem(erros)), erros
    assert not any(e.startswith("numeros[2]") for e in erros), erros


def test_soma_sem_escada_ao_lado_nao_inventa_confronto(tmp_path):
    # Sem escada o erro é o das parcelas (já testado); o confronto não corre nem rebenta.
    erros = erros_da_soma(tmp_path, soma_com(999, ["escada:degrau-a"]), escada=False)
    assert any(e.startswith("numeros[1].parcelas") for e in erros), erros
    assert nao_batem(erros) == [], erros


def test_soma_parcela_que_nao_existe_nao_conta_como_valor_a_menos(tmp_path):
    # Um degrau que não existe é erro de `parcelas`; o confronto não o trata como zero.
    erros = erros_da_soma(tmp_path, soma_com(110, ["escada:degrau-a", "escada:nao-existe"]))
    assert any(e.startswith("numeros[1].parcelas") and "nao-existe" in e for e in erros), erros
    assert nao_batem(erros) == [], erros


def test_valor_zero_aceita_citacao_de_isencao(tmp_path, ficha):
    """02/12: o IVA do ensino e dos seguros é 0 porque a lei os isenta (CIVA
    art. 9.º); nenhuma página oficial escreve «0 %». Só para valor 0, uma
    citação que declare a isenção vale como a do valor."""
    casos = [
        (0, "Estão isentas do imposto as prestações de serviços que tenham por objecto o ensino", True),
        (0, "isentos de imposto os seguros e operações de resseguro", True),
        (0, "Estão sujeitas a imposto as prestações de serviços de ensino", False),
        (6, "Estão isentas do imposto as prestações de serviços de ensino", False),
    ]
    for valor, citacao, passa in casos:
        ficha["numeros"][0]["valor"] = valor
        ficha["numeros"][0]["citacao"] = citacao
        erros = [e for e in sem_caminho(problemas(tmp_path, ficha)) if "citacao" in e]
        assert (erros == []) is passa, f"valor {valor} em «{citacao}»: devia {'passar' if passa else 'falhar'}, deu {erros}"
    ficha["numeros"][0]["valor"] = 0
    ficha["numeros"][0]["citacao"] = "Estão sujeitas a imposto as prestações de serviços de ensino"
    erros = [e for e in sem_caminho(problemas(tmp_path, ficha)) if "citacao" in e]
    assert any("nem declara a isenção" in e for e in erros), erros
