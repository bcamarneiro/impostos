"""Valida as fichas de conteúdo do site dos impostos.

Uso: python3 ferramentas/valida.py <ficheiro.json>...
Sai 0 e imprime `OK <n> ficheiro(s)`, ou sai 1 com uma linha por problema:
`caminho: campo: problema`. Só biblioteca padrão.
"""
import datetime
import json
import pathlib
import re
import sys
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

CAMPOS = {
    "ficha": [
        "tipo", "id", "nome_oficial", "nome_simples", "o_que_e", "de_onde_vem",
        "para_que_serve", "quem_recebe", "destino", "momentos", "numeros", "apoio", "glossario",
    ],
    "fontes": ["tipo", "id", "numeros"],
    "dia": ["tipo", "id", "titulo", "texto", "momentos"],
    "escada": ["tipo", "id", "titulo", "texto", "numeros", "casos"],
    "despesa": ["tipo", "id", "titulo", "texto", "numeros"],
    "soma": ["tipo", "id", "titulo", "texto", "numeros"],
    "pagina": ["tipo", "id", "titulo", "texto"],
}
QUEM_RECEBE = ("estado", "seguranca_social", "camara", "misto")
AMBITOS = ("continente", "nacional")
TIPOS_NUMERO = ("oficial", "calculado")
DATA = re.compile(r"\d{4}-\d{2}-\d{2}")
NBSP = "\u00a0"


def texto_ok(v):
    return isinstance(v, str) and v.strip() != ""


def dominio_oficial(url, regras):
    """O servidor do url é um dos domínios oficiais, ou subdomínio dele."""
    if not isinstance(url, str):
        return False
    try:
        p = urlparse(url.strip())
        host = (p.hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if p.scheme not in ("http", "https") or not host:
        return False
    return any(host == d or host.endswith("." + d) for d in regras["dominios_oficiais"])


# ---------- o valor dentro da citação ----------

def formas_do_valor(valor):
    """Formas escritas do valor: 23,75 / 23.75; 1 500 / 1 500 / 1.500 / 1500."""
    try:
        d = Decimal(str(abs(valor)))
    except InvalidOperation:
        return []
    inteira, _, frac = format(d, "f").partition(".")
    frac = frac.rstrip("0")
    grupos = [inteira]
    if len(inteira) > 3:
        partes = []
        resto = inteira
        while resto:
            partes.insert(0, resto[-3:])
            resto = resto[:-3]
        grupos += [" ".join(partes), NBSP.join(partes), ".".join(partes)]
    formas = []
    for g in grupos:
        if not frac:
            formas.append(g)
        else:
            formas += [g + "," + frac]
            if g.count(".") == 0:
                formas.append(g + "." + frac)
    return formas


ISENCAO = re.compile(r"\bisen(?:to|ta|tos|tas|ção|ções)\b", re.IGNORECASE)


def citacao_declara_isencao(citacao):
    """Para valor 0: a lei isenta sem escrever «0 %» (CIVA art. 9.º, 02/12)."""
    if isinstance(citacao, list):
        return any(isinstance(t, str) and citacao_declara_isencao(t) for t in citacao)
    return isinstance(citacao, str) and bool(ISENCAO.search(citacao))


def citacao_tem_valor(citacao, valor):
    """`citacao` é um texto ou uma lista de textos; o valor está em pelo menos um."""
    if isinstance(citacao, list):
        return any(isinstance(t, str) and citacao_tem_valor(t, valor) for t in citacao)
    for forma in formas_do_valor(valor):
        # zeros decimais a mais contam (12,50 para 12.5; 13,00 para 13), até 2
        # casas: com 3 (1.500) o ponto é o das milhares.
        frac = re.search(r"[.,](\d+)$", forma) if valor != int(valor) else None
        if frac:
            zeros = "0{0,%d}" % max(0, 2 - len(frac.group(1)))
        else:
            zeros = r"(?:[.,]0{1,2})?"
        padrao = (
            r"(?<!\d)(?<!\d[.,])" + re.escape(forma) + zeros
            + r"(?!\d)(?![.,]\d)(?![ \u00a0]\d{3}(?!\d))"
        )
        if re.search(padrao, citacao):
            return True
    return False


# ---------- regras de linguagem ----------

def frases(texto):
    """Parte o texto em frases. O ponto só acaba a frase antes de maiúscula ou do fim."""
    saida, inicio = [], 0
    for m in re.finditer(r"[.!?;:]", texto):
        i = m.start()
        if m.group() == ".":
            resto = texto[i + 1:]
            if resto.strip() == "":
                pass
            elif not (resto[0].isspace() and resto.lstrip()[0].isupper()):
                continue
        saida.append(texto[inicio:i + 1])
        inicio = i + 1
    saida.append(texto[inicio:])
    return [f for f in saida if f.strip()]


def procura_palavra(forma, texto):
    return re.search(r"(?<!\w)" + re.escape(forma) + r"(?!\w)", texto, re.IGNORECASE)


def textos_do_campo(valor):
    """Devolve (lista de textos, é_lista) ou None se o tipo não serve."""
    if isinstance(valor, str):
        return [valor], False
    if isinstance(valor, list) and all(isinstance(t, str) for t in valor):
        return valor, True
    return None


def termos_do_glossario(ficha):
    g = ficha.get("glossario")
    termos = []
    if isinstance(g, list):
        for e in g:
            if isinstance(e, dict) and isinstance(e.get("termo"), str):
                termos.append(e["termo"].strip().lower())
    return termos


def linguagem(valor, caminho, regras, termos, erros):
    """Aplica as regras de linguagem a um valor de um campo de texto."""
    r = textos_do_campo(valor)
    if r is None:
        erros.append((caminho, "tem de ser um texto ou uma lista de textos"))
        return
    textos, e_lista = r
    if e_lista and len(textos) > regras["max_paragrafos_campo"]:
        erros.append((caminho, f"tem {len(textos)} parágrafos, o máximo é {regras['max_paragrafos_campo']}"))
    todo = "\n".join(textos)
    for t in textos:
        for f in frases(t):
            n = len(f.split())
            if n > regras["max_palavras_frase"]:
                erros.append((caminho, f"frase com {n} palavras (máximo {regras['max_palavras_frase']}): «{f.strip()[:40]}…»"))
    for grupo in regras["jargao"]:
        if any(t in [x.lower() for x in grupo] for t in termos):
            continue
        for forma in grupo:
            if procura_palavra(forma, todo):
                erros.append((caminho, f"jargão «{forma}» sem entrada no glossário"))
    for forma in regras["opiniao"]:
        if procura_palavra(forma, todo):
            erros.append((caminho, f"palavra de opinião «{forma}»"))
    for forma in regras["tratamento_proibido"]:
        if procura_palavra(forma, todo):
            erros.append((caminho, f"tratamento proibido «{forma}»"))


def percorre(no, caminho, regras, termos, erros):
    """Procura as chaves de campos_texto a qualquer profundidade."""
    if isinstance(no, dict):
        for k, v in no.items():
            sub = f"{caminho}.{k}" if caminho else k
            if k in regras["campos_texto"]:
                linguagem(v, sub, regras, termos, erros)
            else:
                percorre(v, sub, regras, termos, erros)
    elif isinstance(no, list):
        for i, v in enumerate(no):
            percorre(v, f"{caminho}[{i}]", regras, termos, erros)


def fonte_oficial(obj, caminho, regras, erros, com_excepcao=False):
    """Confere `url` de um objecto: domínio oficial (ou excepção com motivo)."""
    url = obj.get("url")
    if com_excepcao and obj.get("excepcao") is True:
        if not texto_ok(obj.get("motivo")):
            erros.append((f"{caminho}.motivo", "excepção sem motivo"))
        if not texto_ok(url):
            erros.append((f"{caminho}.url", "falta"))
    elif not texto_ok(url):
        erros.append((f"{caminho}.url", "falta"))
    elif not dominio_oficial(url, regras):
        erros.append((f"{caminho}.url", f"domínio não oficial: {url}"))


def citacao_ok(c, caminho, regras, erros):
    """Uma citação é um texto ou uma lista não vazia de textos, cada um dentro do tamanho."""
    if c is None:
        erros.append((caminho, "falta"))
        return False
    if isinstance(c, str):
        textos = [c]
    elif isinstance(c, list) and c and all(isinstance(t, str) for t in c):
        textos = c
    else:
        erros.append((caminho, "tem de ser um texto ou uma lista de textos"))
        return False
    maximo = regras["max_caracteres_citacao"]
    ok = True
    for t in textos:
        if t.strip() == "":
            erros.append((caminho, "falta" if len(textos) == 1 else "tem um texto vazio"))
            ok = False
        elif len(t) > maximo:
            erros.append((caminho, f"tem {len(t)} caracteres, o máximo é {maximo}"))
            ok = False
    return ok


def confere_destino(d, regras, erros):
    if not isinstance(d, dict):
        erros.append(("destino", "tem de ser um objecto"))
        return
    if not isinstance(d.get("tem_destino_proprio"), bool):
        erros.append(("destino.tem_destino_proprio", "tem de ser verdadeiro ou falso"))
    if not texto_ok(d.get("fonte")):
        erros.append(("destino.fonte", "falta"))
    citacao_ok(d.get("citacao"), "destino.citacao", regras, erros)
    fonte_oficial(d, "destino", regras, erros)


def confere_apoio(apoio, regras, erros):
    if not isinstance(apoio, list):
        erros.append(("apoio", "tem de ser uma lista"))
        return
    for i, e in enumerate(apoio):
        p = f"apoio[{i}]"
        if not isinstance(e, dict):
            erros.append((p, "tem de ser um objecto"))
            continue
        for c in ("sobre", "fonte"):
            if not texto_ok(e.get(c)):
                erros.append((f"{p}.{c}", "falta"))
        citacao_ok(e.get("citacao"), f"{p}.citacao", regras, erros)
        fonte_oficial(e, p, regras, erros, com_excepcao=True)


def confere_numero(n, p, ids, regras, erros, parcelas_verifica=None):
    """`p` é o caminho do número no ficheiro (`numeros[0]`, `casos[1].degraus[2]`).
    `parcelas_verifica(x, p_parcelas, erros)` trata uma parcela que não é um id local
    (devolve True se a tratou); sem ela, a parcela tem de estar em `ids`."""
    if not isinstance(n, dict):
        erros.append((p, "tem de ser um objecto"))
        return
    for c in ("id", "rotulo", "unidade"):
        if not texto_ok(n.get(c)):
            erros.append((f"{p}.{c}", "falta"))
    v = n.get("valor")
    valor_ok = isinstance(v, (int, float)) and not isinstance(v, bool)
    if not valor_ok:
        erros.append((f"{p}.valor", "tem de ser um número"))
    # `ano_novo`: números que mudam antes do resto do site (a taxa do ISP muda todas as semanas)
    anos = {regras["ano"]} | {a for pre, a in regras.get("ano_novo", {}).items() if str(n.get("id")).startswith(pre)}
    if n.get("ano") not in anos or isinstance(n.get("ano"), bool):
        erros.append((f"{p}.ano", f"tem de ser {regras['ano']}"))
    if n.get("ambito") not in AMBITOS:
        erros.append((f"{p}.ambito", "tem de ser continente ou nacional"))
    tipo = n.get("tipo")
    if tipo == "oficial":
        if not texto_ok(n.get("fonte")):
            erros.append((f"{p}.fonte", "falta"))
        fonte_oficial(n, p, regras, erros, com_excepcao=True)
        c = n.get("consultado")
        if not isinstance(c, str) or not DATA.fullmatch(c) or not data_valida(c):
            erros.append((f"{p}.consultado", "tem de ser uma data AAAA-MM-DD"))
        if citacao_ok(n.get("citacao"), f"{p}.citacao", regras, erros):
            if valor_ok and not citacao_tem_valor(n["citacao"], v):
                if v == 0 and citacao_declara_isencao(n["citacao"]):
                    pass
                elif v == 0:
                    erros.append((f"{p}.citacao", "não contém o valor 0 nem declara a isenção"))
                else:
                    erros.append((f"{p}.citacao", f"não contém o valor {v}"))
    elif tipo == "calculado":
        if not texto_ok(n.get("conta")):
            erros.append((f"{p}.conta", "falta"))
        parcelas = n.get("parcelas")
        if not isinstance(parcelas, list) or not parcelas:
            erros.append((f"{p}.parcelas", "tem de ser uma lista de ids"))
        else:
            for x in parcelas:
                if x in ids:
                    continue
                if parcelas_verifica is not None and parcelas_verifica(x, f"{p}.parcelas", erros):
                    continue
                erros.append((f"{p}.parcelas", f"id que não existe neste ficheiro: {x}"))
    else:
        erros.append((f"{p}.tipo", "tem de ser oficial ou calculado"))
    if "exemplo" in n:
        confere_exemplo(n["exemplo"], f"{p}.exemplo", regras, erros)


def confere_exemplo(e, p, regras, erros):
    """`exemplo` (opcional) de um número: texto, fonte, url e citação."""
    if not isinstance(e, dict):
        erros.append((p, "tem de ser um objecto"))
        return
    for c in ("texto", "fonte"):
        if not texto_ok(e.get(c)):
            erros.append((f"{p}.{c}", "falta"))
    citacao_ok(e.get("citacao"), f"{p}.citacao", regras, erros)
    fonte_oficial(e, p, regras, erros, com_excepcao=True)


def data_valida(s):
    try:
        datetime.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def confere_ficha(ficha, caminho, regras, erros):
    for campo in CAMPOS["ficha"]:
        if campo not in ficha:
            erros.append((campo, "falta"))
    if ficha.get("tipo", "ficha") != "ficha":
        erros.append(("tipo", "tem de ser ficha"))
    if "id" in ficha and ficha["id"] != caminho.stem:
        erros.append(("id", f"tem de ser o nome do ficheiro ({caminho.stem})"))
    for campo in ("nome_oficial", "nome_simples"):
        if campo in ficha and not texto_ok(ficha[campo]):
            erros.append((campo, "tem de ser um texto"))
    if "quem_recebe" in ficha and ficha["quem_recebe"] not in QUEM_RECEBE:
        erros.append(("quem_recebe", "tem de ser " + ", ".join(QUEM_RECEBE)))
    if "momentos" in ficha and not isinstance(ficha["momentos"], list):
        erros.append(("momentos", "tem de ser uma lista"))
    if "glossario" in ficha and not isinstance(ficha["glossario"], list):
        erros.append(("glossario", "tem de ser uma lista"))
    confere_destino_e_numeros(ficha, regras, erros)


def confere_base(ficha, caminho, tipo, erros):
    """Campos obrigatórios do tipo e `id` igual ao nome do ficheiro; `titulo` é um rótulo."""
    for campo in CAMPOS[tipo]:
        if campo not in ficha:
            erros.append((campo, "falta"))
    if "id" in ficha and ficha["id"] != caminho.stem:
        erros.append(("id", f"tem de ser o nome do ficheiro ({caminho.stem})"))
    if "titulo" in ficha and not texto_ok(ficha["titulo"]):
        erros.append(("titulo", "tem de ser um texto"))


def confere_fontes(ficha, caminho, regras, erros):
    confere_base(ficha, caminho, "fontes", erros)
    confere_destino_e_numeros(ficha, regras, erros)


def confere_destino_e_numeros(ficha, regras, erros):
    if "destino" in ficha:
        confere_destino(ficha["destino"], regras, erros)
    confere_apoio_e_numeros(ficha, regras, erros)


def confere_apoio_e_numeros(ficha, regras, erros, ids_extra=(), parcelas_verifica=None):
    """`apoio` (se existe) e `numeros`; `ids_extra` são outros ids que as parcelas podem usar,
    e `parcelas_verifica` trata parcelas que não são ids deste ficheiro (ver `confere_numero`)."""
    if "apoio" in ficha:
        confere_apoio(ficha["apoio"], regras, erros)
    if "numeros" in ficha:
        numeros = ficha["numeros"]
        if not isinstance(numeros, list) or not numeros:
            erros.append(("numeros", "tem de ter pelo menos um número"))
        else:
            ids = {n.get("id") for n in numeros if isinstance(n, dict)} | set(ids_extra)
            for i, n in enumerate(numeros):
                confere_numero(n, f"numeros[{i}]", ids, regras, erros, parcelas_verifica)


def confere_despesa(ficha, caminho, regras, erros):
    confere_base(ficha, caminho, "despesa", erros)
    confere_apoio_e_numeros(ficha, regras, erros)


def le_escada(f):
    """Abre `escada.json` ao lado da soma. Devolve (escada, None) ou (None, motivo)."""
    try:
        escada = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, f"não há ficheiro {f.name} que se leia"
    if not isinstance(escada, dict):
        return None, f"{f.name} não é um objecto JSON"
    return escada, None


def ids_de_escada(escada):
    """Os ids de `numeros` e dos `degraus` (de qualquer caso) de uma escada."""
    degraus_todos = set()
    casos = escada.get("casos")
    if isinstance(casos, list):
        for c in casos:
            if isinstance(c, dict):
                degraus_todos |= ids_de_numeros(c.get("degraus"))
    return ids_de_numeros(escada.get("numeros")) | degraus_todos


def parcelas_da_escada(caminho):
    """Verificador de parcelas `escada:<id>`: o `<id>` pode ser um id de `numeros` ou de
    `degraus` da escada ao lado do ficheiro. Só é chamado para parcelas com o prefixo."""
    PREFIXO = "escada:"
    escada, motivo = le_escada(caminho.parent / "escada.json")

    def verifica(x, p, erros):
        if not isinstance(x, str) or not x.startswith(PREFIXO):
            return False
        if motivo:
            erros.append((p, f"escada: {motivo}"))
            return True
        id_ = x[len(PREFIXO):]
        if id_ in ids_de_escada(escada):
            return True
        erros.append((p, f"escada: não há id {id_}"))
        return True

    return verifica


def degraus_por_id(escada):
    """Os degraus da escada por id: os dos casos e, se faltarem, os de `numeros`."""
    degraus = {}
    for c in escada.get("casos") or []:
        for g in (c.get("degraus") or []) if isinstance(c, dict) else []:
            if isinstance(g, dict) and isinstance(g.get("id"), str):
                degraus[g["id"]] = g
    for g in escada.get("numeros") or []:
        if isinstance(g, dict) and isinstance(g.get("id"), str):
            degraus.setdefault(g["id"], g)
    return degraus


def confere_conta(ficha, escada, erros):
    """Refaz a conta de cada número calculado: soma dos valores dos degraus apontados
    pelas parcelas `escada:<id>` (as outras parcelas ficam fora) contra o `valor`."""
    degraus = degraus_por_id(escada)
    for i, n in enumerate(ficha.get("numeros") or []):
        if not isinstance(n, dict) or n.get("tipo") != "calculado":
            continue
        ids = [p[len("escada:"):] for p in n.get("parcelas") or []
               if isinstance(p, str) and p.startswith("escada:")]
        v = n.get("valor")
        if not ids or isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        valores = [degraus.get(id_, {}).get("valor") for id_ in ids]
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in valores):
            continue
        soma = sum(valores)
        if abs(soma - v) > 0.005:
            erros.append((f"numeros[{i}].valor", f"não bate com a escada: {v} contra {round(soma, 2)}"))


def confere_soma(ficha, caminho, regras, erros):
    confere_base(ficha, caminho, "soma", erros)
    confere_apoio_e_numeros(ficha, regras, erros, parcelas_verifica=parcelas_da_escada(caminho))
    escada, motivo = le_escada(caminho.parent / "escada.json")
    if not motivo and isinstance(ficha.get("numeros"), list):
        confere_conta(ficha, escada, erros)


def confere_pagina(ficha, caminho, regras, erros):
    confere_base(ficha, caminho, "pagina", erros)
    if "apoio" in ficha:
        confere_apoio(ficha["apoio"], regras, erros)


def ids_de_numeros(numeros):
    """Os ids dos números de uma lista (ignora o que não é objecto com id em texto)."""
    if not isinstance(numeros, list):
        return set()
    return {n["id"] for n in numeros if isinstance(n, dict) and texto_ok(n.get("id"))}


def confere_escada(ficha, caminho, regras, erros):
    confere_base(ficha, caminho, "escada", erros)
    casos = ficha.get("casos")
    degraus_todos = set()
    if isinstance(casos, list):
        for c in casos:
            if isinstance(c, dict):
                degraus_todos |= ids_de_numeros(c.get("degraus"))
    ids_numeros = ids_de_numeros(ficha.get("numeros"))
    confere_apoio_e_numeros(ficha, regras, erros, ids_extra=degraus_todos)
    if "casos" not in ficha:
        return
    if not isinstance(casos, list) or not casos:
        erros.append(("casos", "tem de ter pelo menos um caso"))
        return
    vistos = {}
    if isinstance(ficha.get("numeros"), list):
        for i, n in enumerate(ficha["numeros"]):
            if isinstance(n, dict) and texto_ok(n.get("id")):
                if n["id"] in vistos:
                    erros.append((f"numeros[{i}].id", f"id repetido neste ficheiro: {n['id']}"))
                vistos[n["id"]] = True
    ids_todos = ids_numeros | degraus_todos
    for k, c in enumerate(casos):
        confere_caso(c, f"casos[{k}]", vistos, ids_numeros, ids_todos, regras, erros)


def id_unico(obj, p, vistos, erros):
    """`id` não vazio e que ainda não apareceu em `vistos`."""
    i = obj.get("id")
    if not texto_ok(i):
        erros.append((f"{p}.id", "falta"))
    elif i in vistos:
        erros.append((f"{p}.id", f"id repetido neste ficheiro: {i}"))
    else:
        vistos[i] = True


def confere_caso(c, p, vistos, ids_numeros, ids_todos, regras, erros):
    if not isinstance(c, dict):
        erros.append((p, "tem de ser um objecto"))
        return
    id_unico(c, p, vistos, erros)
    if not texto_ok(c.get("rotulo")):
        erros.append((f"{p}.rotulo", "falta"))
    if not texto_ok(c.get("salario")):
        erros.append((f"{p}.salario", "falta"))
    elif c["salario"] not in ids_numeros:
        erros.append((f"{p}.salario", f"id que não está nos numeros: {c['salario']}"))
    degraus = c.get("degraus")
    if not isinstance(degraus, list) or not degraus:
        erros.append((f"{p}.degraus", "tem de ter pelo menos um degrau"))
        return
    for i, d in enumerate(degraus):
        if isinstance(d, dict):
            id_unico(d, f"{p}.degraus[{i}]", vistos, erros)
        confere_numero(d, f"{p}.degraus[{i}]", ids_todos, regras, erros)


def carrega_ficha(caminho_dia, id_):
    """Abre `impostos/<id>.json` ao lado do dia. Devolve (ficha, None) ou (None, motivo)."""
    if not texto_ok(id_) or "/" in id_ or "\\" in id_ or id_.startswith("."):
        return None, "id inválido"
    f = caminho_dia.parent / "impostos" / f"{id_}.json"
    try:
        ficha = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, f"não há ficheiro impostos/{id_}.json que se leia"
    if not isinstance(ficha, dict):
        return None, f"impostos/{id_}.json não é um objecto JSON"
    return ficha, None


def confere_dia(ficha, caminho, regras, erros):
    confere_base(ficha, caminho, "dia", erros)
    if "apoio" in ficha:
        confere_apoio(ficha["apoio"], regras, erros)
    momentos = ficha.get("momentos")
    if "momentos" not in ficha:
        return
    if not isinstance(momentos, list) or not momentos:
        erros.append(("momentos", "tem de ter pelo menos um momento"))
        return
    vistos = {}
    for k, m in enumerate(momentos):
        confere_momento(m, f"momentos[{k}]", caminho, vistos, erros)


def confere_momento(m, p, caminho, vistos, erros):
    if not isinstance(m, dict):
        erros.append((p, "tem de ser um objecto"))
        return
    id_unico(m, p, vistos, erros)
    if not texto_ok(m.get("quando")):
        erros.append((f"{p}.quando", "falta"))
    if "texto" not in m:
        erros.append((f"{p}.texto", "falta"))
    impostos = m.get("impostos")
    fichas = {}
    if not isinstance(impostos, list) or not impostos:
        erros.append((f"{p}.impostos", "tem de ter pelo menos um id de imposto"))
        impostos = []
    for x in impostos:
        f, motivo = carrega_ficha(caminho, x)
        if f is None:
            erros.append((f"{p}.impostos", f"{x}: {motivo}"))
        else:
            fichas[x] = f
    if "exemplo" in m:
        confere_exemplo_do_dia(m["exemplo"], f"{p}.exemplo", impostos, fichas, erros)


def confere_exemplo_do_dia(e, p, impostos, fichas, erros):
    if not isinstance(e, dict):
        erros.append((p, "tem de ser um objecto"))
        return
    ficha = e.get("ficha")
    if not texto_ok(ficha):
        erros.append((f"{p}.ficha", "falta"))
        return
    if ficha not in impostos:
        erros.append((f"{p}.ficha", f"não é um dos impostos do momento: {ficha}"))
        return
    numero = e.get("numero")
    if not texto_ok(numero):
        erros.append((f"{p}.numero", "falta"))
    elif ficha in fichas and numero not in ids_de_numeros(fichas[ficha].get("numeros")):
        erros.append((f"{p}.numero", f"id que não está nos numeros da ficha {ficha}: {numero}"))


DESPACHO = {
    "dia": confere_dia,
    "escada": confere_escada,
    "despesa": confere_despesa,
    "soma": confere_soma,
    "pagina": confere_pagina,
}


def valida(caminho, regras):
    """Devolve a lista de problemas (`caminho: campo: problema`); vazia se passou."""
    caminho = pathlib.Path(caminho)
    try:
        ficha = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"{caminho}: ficheiro: não se lê como JSON ({e})"]
    erros = []
    if not isinstance(ficha, dict):
        return [f"{caminho}: ficheiro: tem de ser um objecto JSON"]
    tipo = ficha.get("tipo")
    if tipo == "ficha":
        confere_ficha(ficha, caminho, regras, erros)
    elif tipo == "fontes":
        confere_fontes(ficha, caminho, regras, erros)
    elif tipo in DESPACHO:
        DESPACHO[tipo](ficha, caminho, regras, erros)
    else:
        erros.append(("tipo", "falta ou desconhecido (" + ", ".join(CAMPOS) + ")"))
    percorre(ficha, "", regras, termos_do_glossario(ficha), erros)
    return [f"{caminho}: {campo}: {problema}" for campo, problema in erros]


def main(argv):
    if not argv:
        print("uso: valida.py <ficheiro.json>...", file=sys.stderr)
        return 2
    regras_json = pathlib.Path(__file__).resolve().parent.parent / "conteudo" / "regras.json"
    regras = json.loads(regras_json.read_text(encoding="utf-8"))
    todos = []
    for a in argv:
        todos += valida(pathlib.Path(a), regras)
    if todos:
        print("\n".join(todos))
        return 1
    print(f"OK {len(argv)} ficheiro(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
