"""DAD15. Obtenção explícita e validação da referência territorial do Pará."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

URL = "https://servicodados.ibge.gov.br/api/v1/localidades/estados/15/municipios"
VERSAO = "Divisão Regional do Brasil 2017 (IBGE)"
REFERENCIA = Path(__file__).resolve().parent / "ibge"
ARQUIVO = "municipios_pa.json"
MANIFESTO = "manifesto.json"


def identificar(objeto, tamanho):
    codigo, nome = objeto["id"], objeto["nome"]
    if (type(codigo) is not int or len(str(codigo)) != tamanho or not str(codigo).startswith("15")
            or not isinstance(nome, str) or not nome.strip()):
        raise ValueError("Código ou nome territorial inválido no Pará")
    return str(codigo), nome.strip()


def validar(conteudo):
    itens = json.loads(conteudo)
    if not isinstance(itens, list) or not itens:
        raise ValueError("Resposta de localidades vazia ou fora do formato")
    municipios, imediatas, intermediarias = {}, {}, {}
    for item in itens:
        try:
            municipio, nome = identificar(item, 7)
            imediata = item["regiao-imediata"]
            regiao, rotulo = identificar(imediata, 6)
            intermediaria = imediata["regiao-intermediaria"]
            pai, rotulo_pai = identificar(intermediaria, 4)
            uf = intermediaria["UF"]
            if uf["id"] != 15 or uf["sigla"] != "PA":
                raise ValueError("UF incompatível com o recorte do Pará")
        except (KeyError, TypeError) as exc:
            raise ValueError("Estrutura da API de Localidades incompatível") from exc
        if municipio in municipios:
            raise ValueError(f"Código municipal duplicado no IBGE {municipio}")
        if (imediatas.setdefault(regiao, (rotulo, pai)) != (rotulo, pai)
                or intermediarias.setdefault(pai, rotulo_pai) != rotulo_pai):
            raise ValueError("Hierarquia regional inconsistente")
        municipios[municipio] = dict(
            co_municipio=municipio, no_municipio=nome,
            co_regiao_imediata=regiao, no_regiao_imediata=rotulo,
            co_regiao_intermediaria=pai, no_regiao_intermediaria=rotulo_pai,
            co_uf=str(uf["id"]), sg_uf=uf["sigla"],
        )
    # Detecta truncamento mesmo que os 22 códigos do SIE estejam presentes.
    if len(municipios) != 144 or len(imediatas) != 21:
        raise ValueError("Conferir versão territorial do PA ou resposta incompleta (144 municípios, 21 regiões)")
    return municipios


def carregar(pasta=REFERENCIA):
    meta = json.loads((pasta / MANIFESTO).read_text(encoding="utf-8"))
    bruto = (pasta / ARQUIVO).read_bytes()
    if hashlib.sha256(bruto).hexdigest() != meta.get("sha256"):
        raise ValueError("SHA-256 territorial divergente")
    if (meta.get("url_ibge") != URL or meta.get("versao_territorial") != VERSAO
            or not meta.get("obtido_em") or not meta.get("url_obtencao")):
        raise ValueError("Origem ou versão territorial incompatível")
    municipios = validar(bruto)
    if meta.get("municipios") != len(municipios):
        raise ValueError("Quantidade territorial divergente do manifesto")
    return municipios, meta


def atualizar(pasta, timeout=30):
    if timeout <= 0:
        raise ValueError("Timeout deve ser positivo")
    try:
        with urlopen(URL, timeout=timeout) as resposta:
            bruto = resposta.read()
    except (URLError, OSError) as exc:
        raise RuntimeError(f"Falha na API do IBGE ({type(exc).__name__}). Referência preservada.") from exc
    municipios = validar(bruto)
    agora = datetime.now(timezone.utc).isoformat()
    meta = dict(url_ibge=URL, versao_territorial=VERSAO, origem="API de Localidades",
                url_obtencao=URL, obtido_em=agora, extraido_api_em=agora,
                sha256=hashlib.sha256(bruto).hexdigest(), municipios=len(municipios))
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / ARQUIVO).write_bytes(bruto)
    (pasta / MANIFESTO).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida", type=Path, required=True, help="Pasta da nova referência")
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    try:
        print(atualizar(args.saida, args.timeout))
    except (OSError, ValueError, RuntimeError) as erro:
        parser.error(str(erro))
