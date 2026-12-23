"""DAD14 — elegibilidade anual. Não distribui valores municipais por escola."""
import argparse
import asyncio
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
DOCS = PASTA.parents[1] / "docs" / "gastos-educacao"
ANOS = range(2022, 2026)
CHAVE = ("nu_ano_censo", "co_entidade", "co_municipio")
MATRICULAS = ("qt_mat_fund", "qt_mat_fund_ai", "qt_mat_fund_af", "qt_mat_inf", "qt_mat_med")
SITUACAO = "tp_situacao_funcionamento"
CAMPOS = {
    "infraestrutura": """
        in_agua_potavel in_energia_rede_publica in_esgoto_rede_publica in_lixo_servico_coleta
        in_banheiro in_banheiro_pne in_biblioteca in_sala_leitura in_laboratorio_ciencias
        in_laboratorio_informatica in_sala_multiuso in_sala_atendimento_especial in_cozinha
        in_refeitorio in_quadra_esportes in_patio_coberto in_auditorio""".split(),
    "acessibilidade": """
        in_acessibilidade_rampas in_acessibilidade_corrimao in_acessibilidade_elevador
        in_acessibilidade_pisos_tateis in_acessibilidade_vao_livre qt_salas_utilizadas_acessiveis
        in_acessibilidade_inexistente in_acessibilidade_sinal_tatil in_acessibilidade_sinal_sonoro
        in_acessibilidade_sinal_visual tp_aee in_sala_atendimento_especial in_reserva_pcd
        qt_prof_psicologo qt_prof_assist_social""".split(),
    "conectividade": """
        in_internet in_internet_alunos in_internet_administrativo in_internet_aprendizagem
        in_internet_comunidade in_banda_larga in_acesso_internet_computador
        in_aces_internet_disp_pessoais tp_rede_local in_computador in_desktop_aluno
        qt_desktop_aluno in_comp_portatil_aluno qt_comp_portatil_aluno in_tablet_aluno
        qt_tablet_aluno in_redes_sociais""".split(),
}


def ler_csv(arquivos, obrigatorias=(), alternativas=()):
    for caminho in arquivos:
        with caminho.open(encoding="utf-8-sig", newline="") as f:
            cabecalho = f.readline()
            f.seek(0)
            leitor = csv.DictReader(f, delimiter=";" if ";" in cabecalho else ",")
            nomes = [c.strip().lower() for c in leitor.fieldnames or []]
            if len(nomes) != len(set(nomes)) or not set(obrigatorias) <= set(nomes):
                raise ValueError(f"Cabeçalho incompatível em {caminho.name}")
            if alternativas and not set(alternativas).intersection(nomes):
                raise ValueError(f"Sem campo de matrícula do Fundamental em {caminho.name}")
            leitor.fieldnames = nomes
            for linha in leitor:
                if None in linha or None in linha.values():
                    raise ValueError(f"Linha malformada em {caminho.name}, {leitor.line_num}")
                yield {k: v.strip() for k, v in linha.items()}


def gravar(caminho, linhas, campos=None):
    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos or list(linhas[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)


def universo():
    pares = {}
    for r in ler_csv([PASTA / "universo.csv"]):
        chave = int(r["exercicio"]), r["ibge"]
        if chave in pares or not re.fullmatch(r"15[0-9]{5}", chave[1]):
            raise ValueError("Chave inválida ou repetida no universo da DAD12")
        pares[chave] = r["municipio"]
    municipios = {m for _, m in pares}
    if len(municipios) != 22 or set(pares) != {(a, m) for a in ANOS for m in municipios}:
        raise ValueError("Revisar recorte temporal e territorial da DAD12")
    return dict(sorted(pares.items()))


def financeiro(registros, pares):
    estados, contagens, vistas = {}, Counter(), set()
    for r in registros:
        chave = int(r["exercicio"]), str(r["ibge"])
        conta, estado = r["conta"], r["estado"]
        if chave not in pares:
            contagens["fora_recorte"] += 1
            continue
        if (chave, conta) in vistas:
            raise ValueError(f"Conta duplicada em {chave}, {conta}")
        vistas.add((chave, conta))
        valor = r.get("valor_centavos", r.get("valor_brl"))
        if estado in ("declarado", "zero_declarado"):
            if valor in (None, "") or not Decimal(valor).is_finite():
                raise ValueError(f"Declaração sem valor em {chave}, {conta}")
            if Decimal(valor) == 0:
                estado = "zero_declarado"
            elif estado == "zero_declarado":
                raise ValueError("Zero declarado inconsistente")
        elif estado not in ("anexo_sem_linhas", "sem_linha", "sem_valor") or valor not in (None, ""):
            raise ValueError(f"Estado financeiro inconsistente em {chave}, {conta}")
        contagens[estado] += 1
        if conta == "12.361":
            estados[chave] = estado
    return {k: estados.get(k, "sem_registro") for k in pares}, contagens


def numero(v):
    if v is None or v == "":
        return None
    return int(v) if re.fullmatch(r"[0-9]+", str(v)) else -1


def fundamental(r):
    total, ai, af = (numero(r.get(k)) for k in MATRICULAS[:3])
    if -1 in (total, ai, af):
        return None, "matricula_invalida"
    if total is not None:
        if (ai or 0) + (af or 0) > total or (None not in (ai, af) and ai + af != total):
            return None, "matricula_divergente"
        return total > 0, "total"
    if (ai or 0) > 0 or (af or 0) > 0 or ai == af == 0:
        return (ai or 0) + (af or 0) > 0, "segmentos"
    return None, "sem_etapa"


def disponivel(r, area):
    for campo in CAMPOS[area]:
        v = numero(r.get(campo))
        if v is None or v < 0:
            continue
        if campo.startswith("qt_") or v in (0, 1):
            return True
        if (campo == "tp_aee" and v == 2) or (campo == "tp_rede_local" and v in (2, 3)):
            return True
    return False


def codigo(r, campo):
    return str(r[campo]) if r[campo] is not None else ""


def chave_escola(r):
    ano = numero(r["nu_ano_censo"])
    if ano not in ANOS:
        raise ValueError(f"Ano escolar fora do período da DAD14 ou inválido ({ano})")
    return ano, codigo(r, "co_entidade")


def indexar(registros):
    indice = defaultdict(list)
    for r in registros:
        indice[chave_escola(r)].append(r)
    return indice


ATRIBUTOS = ("no_entidade", "tp_dependencia", "tp_localizacao", SITUACAO)


def por_chave(registros):
    indice = {}
    for r in registros:
        chave = (*chave_escola(r), codigo(r, "co_municipio"))
        if chave in indice:
            raise ValueError(f"Chave duplicada na conciliação cadastral {chave}")
        indice[chave] = r
    return indice


def conciliar_perfis(escolas, perfis):
    """Usa os atributos do perfil anual sem alterar a origem dos 17 indicadores."""
    base, cadastro = por_chave(escolas), por_chave(perfis)
    if base.keys() != cadastro.keys():
        raise ValueError("Divergência de chaves entre infraestrutura e perfis escolares")
    divergencias = {a: Counter(dict.fromkeys(ATRIBUTOS, 0)) for a in ANOS}
    for chave, r in base.items():
        for campo in ATRIBUTOS:
            valor = cadastro[chave][campo]
            if r.get(campo) != valor:
                divergencias[chave[0]][campo] += 1
            r[campo] = valor
    return divergencias


def ler_recorte(z, nome, pares, campos, manifesto):
    """Confere o MD5 publicado no pacote e lê somente as colunas do recorte."""
    arquivo = next(k for k in z.namelist() if Path(k).name.lower() == nome.lower())
    md5 = hashlib.md5(usedforsecurity=False)
    with z.open(arquivo) as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            md5.update(bloco)
    if md5.hexdigest() != manifesto[nome.lower()]:
        raise ValueError(f"Conteúdo divergente do manifesto INEP em {nome}")
    with z.open(arquivo) as f:
        leitor = csv.reader(io.TextIOWrapper(f, encoding="latin1", newline=""), delimiter=";")
        cab = [k.lower() for k in next(leitor)]
        indices = {k: cab.index(k) for k in CHAVE + campos}
        for row in leitor:
            if row and (int(row[indices["nu_ano_censo"]]), row[indices["co_municipio"]]) in pares:
                yield {k: row[i] for k, i in indices.items()}


def censo_anual(pasta, pares, escolas):
    """Verifica cadastro e contagens dos quatro ZIPs sem extrair a base nacional."""
    base = por_chave(escolas)
    registros, evidencias = [], {}
    for ano in ANOS:
        pacote = pasta / f"microdados_censo_escolar_{ano}{'_' if ano == 2025 else ''}.zip"
        with zipfile.ZipFile(pacote) as z:
            lista = next(k for k in z.namelist() if Path(k).name.startswith("md5_microdados"))
            manifesto = {}
            for linha in z.read(lista).decode("ascii").splitlines():
                if linha.strip():
                    digest, nome = linha.split()
                    manifesto[nome.lstrip("*").lower()] = digest.lower()
            xlsx = next(k for k in z.namelist() if k.endswith(".xlsx") and "~$" not in k)
            nome = f"microdados_ed_basica_{ano}.csv" if ano < 2025 else "Tabela_Escola_2025_V2.csv"
            flags = ("in_fund", "in_fund_ai", "in_fund_af")
            campos = ATRIBUTOS + (MATRICULAS + flags if ano < 2025 else ())
            cadastro = por_chave(ler_recorte(z, nome, pares, campos, manifesto))
            if cadastro.keys() != {k for k in base if k[0] == ano}:
                raise ValueError(f"Chaves Censo/perfil divergentes em {ano}")
            for chave, r in cadastro.items():
                if any(str(base[chave][k]) != r[k] for k in ATRIBUTOS):
                    raise ValueError(f"Cadastro Censo/perfil divergente em {chave}")
            fontes = [nome]
            if ano < 2025:
                mat = cadastro
                for chave, r in mat.items():
                    for flag, qt in zip(flags, MATRICULAS[:3], strict=True):
                        n = numero(r[qt])
                        if n == -1 or numero(r[flag]) != (None if n is None else int(n > 0)):
                            raise ValueError(f"{flag} e {qt} divergentes em {chave}")
            else:
                fontes.append("Tabela_Matricula_2025_V2.csv")
                mat = por_chave(ler_recorte(z, fontes[-1], pares, MATRICULAS + ("tp_dependencia",), manifesto))
                if not mat.keys() <= cadastro.keys() or any(
                    r["tp_dependencia"] != cadastro[k]["tp_dependencia"] for k, r in mat.items()
                ):
                    raise ValueError("Matrícula de 2025 incompatível com o cadastro")
            registros.extend(mat.values())
            evidencias[ano] = dict(
                pacote=pacote.name, dicionario_sha256=hashlib.sha256(z.read(xlsx)).hexdigest(),
                md5_conferidos={n: manifesto[n.lower()] for n in fontes},
                cadastros_conferidos=len(cadastro), linhas_matricula=len(mat),
                sem_linha_matricula=len(cadastro) - len(mat),
                divergencias_cadastro=0, divergencias_in_fund=0 if ano < 2025 else None,
            )
    return registros, evidencias


def classificar(escolas, estados, matriculas=None, fatos=None):
    """Uma linha por INEP/ano. Duplicatas ficam bloqueadas para revisão."""
    grupos = indexar(escolas)
    extras = indexar(matriculas or [])
    fatos = {a: indexar(rs) for a, rs in (fatos or {}).items()}
    diagnostico = {}
    for fonte, indice in {"escolas": grupos, "matriculas": extras, **fatos}.items():
        diagnostico[fonte] = {
            "linhas": sum(map(len, indice.values())),
            "excedentes_duplicados": sum(len(v) - 1 for v in indice.values()),
            "chaves_sem_escola": len(indice.keys() - grupos.keys()),
        }
    saida = []
    for (ano, inep), linhas in sorted(grupos.items()):
        # Sem código não há identidade para deduplicar. Preservar cada rejeição.
        conjuntos = [linhas] if inep else [[r] for r in linhas]
        for conjunto in conjuntos:
            r = conjunto[0].copy()
            motivos = []
            if len(conjunto) > 1:
                motivos.append("escola_duplicada")
                for k in list(r):
                    if any(outro.get(k) != r[k] for outro in conjunto):
                        r[k] = None
            if not re.fullmatch(r"15[0-9]{6}", inep):
                motivos.append("inep_invalido")
            ibge = codigo(r, "co_municipio")
            par = ano, ibge
            if not re.fullmatch(r"15[0-9]{5}", ibge) or numero(r.get("vinculos", 1)) != 1:
                motivos.append("municipio_invalido")
            elif par not in estados:
                motivos.append("fora_recorte")
            rede = numero(r.get("tp_dependencia"))
            if rede != 3:
                motivos.append({1: "federal", 2: "estadual", 4: "privada"}.get(rede, "rede_invalida"))
            situacao = numero(r.get(SITUACAO))
            if SITUACAO in r and situacao != 1:
                motivos.append("inativa" if situacao in (2, 3, 4) else "situacao_indeterminada")

            complemento = extras.get((ano, inep), []) if "inep_invalido" not in motivos else []
            erro = None
            if len(complemento) > 1:
                erro = "matricula_duplicada"
            elif complemento and codigo(complemento[0], "co_municipio") != ibge:
                erro = "municipio_matricula_divergente"
            elif complemento:
                for k in MATRICULAS:
                    valor = complemento[0].get(k)
                    if valor not in ("", None):
                        if r.get(k) not in ("", None) and numero(r[k]) != numero(valor):
                            erro = "matricula_divergente"
                        r[k] = valor
            oferta, evidencia = (None, erro) if erro else fundamental(r)
            if matriculas is not None and not complemento and evidencia == "sem_etapa":
                evidencia = "sem_linha_matricula"
            if oferta is not True:
                motivos.append(evidencia if oferta is None else "sem_matricula_fundamental")
            estado = "sem_vinculo" if "municipio_invalido" in motivos else estados.get(par, "sem_vinculo")
            tem_dca = estado in ("declarado", "zero_declarado")
            escolar = not motivos
            item = dict(
                ano=ano, co_entidade=inep, no_entidade=r.get("no_entidade"),
                co_municipio=ibge, no_municipio=r.get("no_municipio"),
                dependencia_administrativa=rede, localizacao=numero(r.get("tp_localizacao")),
                situacao_funcionamento=situacao, campo_situacao_disponivel=SITUACAO in r,
                oferece_ensino_fundamental=oferta, evidencia_etapa=evidencia,
                qt_mat_fund=r.get("qt_mat_fund"), qt_mat_fund_ai=r.get("qt_mat_fund_ai"),
                qt_mat_fund_af=r.get("qt_mat_fund_af"),
                outra_etapa_observada=any((numero(r.get(k)) or 0) > 0 for k in MATRICULAS[3:]),
                elegivel_escolar=escolar, estado_12361=estado, possui_dados_financeiros=tem_dca,
                linhas_origem=len(conjunto), motivos_escolares="|".join(motivos),
            )
            if not tem_dca:
                motivos.append("financeiro_" + estado)
            for area in CAMPOS:
                registros = fatos[area].get((ano, inep), []) if area in fatos else conjunto
                ok = (
                    "inep_invalido" not in motivos and len(registros) == 1
                    and disponivel(registros[0], area)
                )
                item["possui_dados_" + area] = ok
                item["elegivel_comparacao_" + area] = escolar and tem_dca and ok
                if not ok:
                    motivos.append(("duplicidade_" if len(registros) > 1 else "sem_dados_") + area)
            item["motivo_inelegibilidade"] = "|".join(motivos)
            saida.append(item)
    return saida, diagnostico


def resumo(linhas):
    municipais = [r for r in linhas if r["dependencia_administrativa"] == 3]
    ativas = [r for r in municipais if r["situacao_funcionamento"] == 1]
    aptas = [r for r in linhas if r["elegivel_escolar"]]
    resultado = dict(
        registros=len(linhas), municipais=len(municipais),
        municipais_ativas=len(ativas),
        municipais_ativas_zero_fund=sum(r["oferece_ensino_fundamental"] is False for r in ativas),
        municipais_ativas_fund_desconhecido=sum(r["oferece_ensino_fundamental"] is None for r in ativas),
        municipais_etapa_indeterminada=sum(r["oferece_ensino_fundamental"] is None for r in municipais),
        municipais_fundamental=sum(r["oferece_ensino_fundamental"] is True for r in municipais),
        elegiveis_escolares=len(aptas),
        com_financeiro=sum(r["possui_dados_financeiros"] for r in linhas),
        elegiveis_com_financeiro=sum(r["possui_dados_financeiros"] for r in aptas),
        elegiveis_alguma_comparacao=sum(
            any(r["elegivel_comparacao_" + a] for a in CAMPOS) for r in aptas
        ),
    )
    for area in CAMPOS:
        n = sum(r["possui_dados_" + area] for r in aptas)
        resultado["com_" + area] = n
        resultado["cobertura_pct_" + area] = round(100 * n / len(aptas), 2) if aptas else None
        finais = sum(r["elegivel_comparacao_" + area] for r in aptas)
        resultado["comparacao_" + area] = finais
        resultado["cobertura_comparacao_pct_" + area] = round(100 * finais / len(aptas), 2) if aptas else None
    if municipais and all(r["oferece_ensino_fundamental"] is None for r in municipais):
        for k in resultado:
            if k.startswith(("elegiveis_", "comparacao_", "com_")) and k != "com_financeiro":
                resultado[k] = None
        resultado["municipais_fundamental"] = None
    return resultado


def referencias_dad06(pares):
    """Totais históricos agregados, nunca utilizados para classificar escolas."""
    grupos = defaultdict(dict)
    for ano in ANOS:
        arquivo = DOCS.parent / "analise-temporal-infraestrutura" / "evidencias" / "dad06" / (
            f"DAD06_Q8B_{ano}_otimizada.csv"
        )
        for r in ler_csv([arquivo]):
            chave = int(r["ano"]), r["municipio"]
            if chave[0] != ano or r["indicador"] in grupos[chave]:
                raise ValueError("Ano inconsistente ou indicador repetido na DAD06")
            grupos[chave][r["indicador"]] = int(r["observacoes_grupo"]), int(r["validos"])
    if grupos.keys() != pares.keys():
        raise ValueError("Recortes DAD06 e DAD12 divergentes")
    totais = {}
    for chave, indicadores in grupos.items():
        if set(indicadores) != set(CAMPOS["infraestrutura"]) or len(set(indicadores.values())) != 1:
            raise ValueError("Revisar o histórico DAD06 antes de resumir os 17 campos em conjunto")
        totais[chave] = next(iter(indicadores.values()))
    return totais


def relatorio(pasta, pares, estados, linhas, auditoria):
    pasta.mkdir(parents=True, exist_ok=True)
    por_par, por_ano, redes = defaultdict(list), defaultdict(list), defaultdict(set)
    anos_por_inep = defaultdict(set)
    for r in linhas or []:
        por_par[r["ano"], r["co_municipio"]].append(r)
        if (r["ano"], r["co_municipio"]) in pares:
            por_ano[r["ano"]].append(r)
            if "inep_invalido" not in r["motivos_escolares"]:
                anos_por_inep[r["co_entidade"]].add(r["ano"])
                if r["dependencia_administrativa"] in (1, 2, 3, 4):
                    redes[r["co_entidade"]].add(r["dependencia_administrativa"])
    historico = referencias_dad06(pares) if linhas is None else {}
    municipal = []
    sem_base = dict.fromkeys(resumo([]))
    for (ano, ibge), nome in pares.items():
        chave = ano, ibge
        grupo = por_par[chave]
        estado = estados[chave]
        status = "sem_fonte_escolar" if linhas is None else "sem_linhas"
        if grupo:
            status = "observado"
            if all(r["oferece_ensino_fundamental"] is None for r in grupo):
                status = "etapa_indeterminada"
        observacoes, validos = historico.get(chave, (None, None))
        municipal.append(dict(
            ano=ano, co_municipio=ibge, no_municipio=nome, estado_12361=estado,
            possui_dados_financeiros=estado in ("declarado", "zero_declarado"),
            base_escolar=status, observacoes_historicas_dad06=observacoes,
            validos_por_campo_infra_dad06=validos,
            **(resumo(grupo) if grupo else sem_base),
        ))
    gravar(pasta / "resumo_elegibilidade_municipal.csv", municipal)
    auditoria["financeiro_por_ano"] = {
        a: Counter(v for (ano, _), v in estados.items() if ano == a) for a in ANOS
    }
    auditoria["sem_financeiro"] = [
        [r["ano"], r["co_municipio"], r["no_municipio"], r["estado_12361"]]
        for r in municipal if not r["possui_dados_financeiros"]
    ]
    auditoria["escolar"] = None
    if historico:
        auditoria["historico_dad06"] = {}
        for a in ANOS:
            n = sum(t for (ano, _), (t, _) in historico.items() if ano == a)
            v = sum(v for (ano, _), (_, v) in historico.items() if ano == a)
            auditoria["historico_dad06"][a] = dict(
                observacoes=n, validos_por_campo_infra=v, cobertura_pct_por_campo=round(100 * v / n, 2)
            )
    if linhas is not None:
        motivos = Counter(m for r in linhas for m in r["motivo_inelegibilidade"].split("|") if m)
        recorte = [r for ano in ANOS for r in por_ano[ano]]
        municipais = [r for r in recorte if r["dependencia_administrativa"] == 3]
        elegiveis = [r for r in recorte if r["elegivel_escolar"]]
        auditoria["escolar"] = dict(
            periodo=resumo(recorte) if recorte else None,
            por_ano={a: resumo(por_ano[a]) if por_ano[a] else None for a in ANOS},
            inep_distintos=len(anos_por_inep),
            inep_municipais=len({r["co_entidade"] for r in municipais if "inep_invalido" not in r["motivos_escolares"]}),
            inep_municipais_ativas=len({r["co_entidade"] for r in municipais
                                        if r["situacao_funcionamento"] == 1 and "inep_invalido" not in r["motivos_escolares"]}),
            inep_elegiveis=len({r["co_entidade"] for r in elegiveis}),
            inep_comparacao={
                a: len({r["co_entidade"] for r in elegiveis if r["elegivel_comparacao_" + a]})
                for a in CAMPOS
            },
            motivos_escolares_combinados=Counter(r["motivos_escolares"] for r in recorte if r["motivos_escolares"]),
            sem_observacao_por_ano={a: sum(a not in anos for anos in anos_por_inep.values()) for a in ANOS},
            inep_mudanca_rede=sorted(k for k, v in redes.items() if len(v) > 1),
            municipais_fund_com_outra_etapa=sum(
                r["dependencia_administrativa"] == 3 and r["oferece_ensino_fundamental"] is True
                and r["outra_etapa_observada"] for r in recorte
            ),
            motivos_na_base=motivos,
            vinculos_invalidos=motivos["municipio_invalido"],
            registros_fora_universo=len(linhas) - len(recorte),
        )
        if linhas:
            gravar(pasta / "escolas_elegiveis.csv", linhas)
            lacunas = [
                dict(co_entidade=inep, ano=a) for inep, anos in sorted(anos_por_inep.items())
                for a in ANOS if a not in anos
            ]
            gravar(pasta / "lacunas_escola_ano.csv", lacunas, ["co_entidade", "ano"])
            amostra = []
            for grupo in por_par.values():
                for r in grupo:
                    if any(r["elegivel_comparacao_" + a] for a in CAMPOS):
                        amostra.append(r)
                        break
            gravar(pasta / "amostra_escolas_elegiveis.csv", amostra, list(linhas[0]))
    caminho = pasta / "auditoria_dad14.json"
    caminho.write_text(json.dumps(auditoria, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def consultas():
    texto = (PASTA / "sql" / "escolas_elegiveis.sql").read_text(encoding="utf-8")
    return dict(bloco.split("\n", 1) for bloco in texto.split("-- @")[1:])


def colunas_opcionais(catalogo, tabela, campos):
    colunas = {}
    for r in catalogo:
        if (r["schema_name"], r["table_name"]) != tabela:
            continue
        nome = r["column_name"]
        if nome.lower() in campos:
            if nome.lower() in colunas:
                raise ValueError(f"Coluna ambígua em {tabela}")
            colunas[nome.lower()] = '"' + nome + '"'
    return colunas


def sql_matriculas(catalogo, origem):
    if not re.fullmatch(r"(bronze|silver|gold)\.[a-zA-Z_][a-zA-Z_0-9]*", origem):
        raise ValueError("Informe schema.tabela de matrículas")
    tabela = tuple(origem.split("."))
    colunas = colunas_opcionais(catalogo, tabela, CHAVE + MATRICULAS)
    if not set(CHAVE) <= colunas.keys() or not set(MATRICULAS[:3]) & colunas.keys():
        raise ValueError("Fonte de matrículas sem as chaves ou sem campos de Fundamental")
    return (f'SELECT {", ".join(colunas.values())} FROM "{tabela[0]}"."{tabela[1]}" '
            f'WHERE {colunas["nu_ano_censo"]} BETWEEN 2022 AND 2025')


async def postgres(args):
    import asyncpg
    from dotenv import dotenv_values

    cfg = dotenv_values(args.env_file)
    conn = await asyncpg.connect(
        host=cfg["DB_HOST"], port=int(cfg.get("DB_PORT", 5432)), user=cfg["DB_USER"],
        password=cfg["DB_PASS"], database=cfg["DB_NAME"], timeout=8, command_timeout=60,
    )
    try:
        sql = consultas()
        async with conn.transaction(isolation="repeatable_read", readonly=True):
            catalogo = await conn.fetch(sql["catalogo"])
            if args.inspecionar:
                args.saida.mkdir(parents=True, exist_ok=True)
                gravar(args.saida / "catalogo_dad14.csv", [dict(r) for r in catalogo])
                return
            campos = colunas_opcionais(catalogo, ("silver", "infraestrutura_comum"), (SITUACAO, *MATRICULAS))
            sql["escolas"] = sql["escolas"].replace(
                "/* opcionais */", "".join(", i." + c for c in campos.values())
            )
            if args.matriculas_pg:
                sql["matriculas"] = sql_matriculas(catalogo, args.matriculas_pg)
            dados = {}
            for nome, consulta in sql.items():
                if nome != "catalogo":
                    dados[nome] = [
                        {k.lower(): v for k, v in r.items()} for r in await conn.fetch(consulta)
                    ]
            return dados
    finally:
        await conn.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    fonte = cli.add_mutually_exclusive_group(required=True)
    fonte.add_argument("--referencias", action="store_true", help="Somente DAD13 e totais históricos DAD06")
    fonte.add_argument("--escolas", type=Path, nargs="+", help="CSV anual ou consolidado do recorte")
    fonte.add_argument("--env-file", type=Path, help="PostgreSQL do SIE")
    cli.add_argument("--inspecionar", action="store_true", help="Exportar somente catálogo PostgreSQL")
    mat = cli.add_mutually_exclusive_group()
    mat.add_argument("--matriculas", type=Path, nargs="+")
    mat.add_argument("--censo-dir", type=Path, help="Pasta com os quatro ZIPs do Censo Escolar")
    mat.add_argument("--matriculas-pg", help="schema.tabela anual validada no catálogo")
    cli.add_argument("--saida", type=Path, required=True)
    args = cli.parse_args()
    if (args.inspecionar or args.matriculas_pg or args.censo_dir) and not args.env_file:
        cli.error("Inspeção, matrícula SQL e conciliação dos ZIPs exigem --env-file")
    if args.referencias and args.matriculas:
        cli.error("Matrículas exigem uma base escolar")
    if not args.inspecionar and (args.saida / "escolas_elegiveis.csv").exists():
        cli.error("Escolha outra pasta para preservar a extração escolar anterior")
    pares = universo()
    dados = {}
    if args.env_file:
        try:
            dados = asyncio.run(postgres(args))
        except Exception as exc:
            cli.error(f"Falha na leitura PostgreSQL ({type(exc).__name__}). Verifique conexão e catálogo.")
        if args.inspecionar:
            return
    else:
        dados["financeiro"] = ler_csv([DOCS / "matriz_finbra_postgresql.csv"])
        if args.escolas:
            dados["escolas"] = ler_csv(args.escolas, (*CHAVE, "tp_dependencia"))
    if args.matriculas:
        dados["matriculas"] = ler_csv(args.matriculas, CHAVE, MATRICULAS[:3])
    estados, contagens = financeiro(dados.pop("financeiro"), pares)
    auditoria = dict(
        financeiro="PostgreSQL" if args.env_file else "matriz DAD13",
        contas=contagens, matriculas=args.matriculas_pg or [p.name for p in args.matriculas or []],
        arquivos_escolares=[p.name for p in args.escolas or []],
    )
    linhas = None
    if args.env_file:
        auditoria["divergencias_infra_perfil"] = conciliar_perfis(dados["escolas"], dados.pop("perfis"))
        if args.censo_dir:
            dados["matriculas"], auditoria["censo"] = censo_anual(args.censo_dir, pares, dados["escolas"])
            auditoria["matriculas"] = "Censo Escolar INEP"
    if not args.referencias:
        linhas, auditoria["fontes"] = classificar(
            dados.pop("escolas"), estados, dados.pop("matriculas", None), dados
        )
    relatorio(args.saida, pares, estados, linhas, auditoria)
    print("12.361", auditoria["financeiro_por_ano"])
    print("Escola/ano", auditoria["escolar"]["periodo"] if linhas else "sem base escolar")


if __name__ == "__main__":
    main()
