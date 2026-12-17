"""Gera um Short com versiculo + reflexao e publica no canal do idioma (CANAL=pt|en|es).

O versiculo vem sempre do arquivo da Biblia; a IA escreve apenas a reflexao.
"""
import asyncio
import json
import os
import random
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

BASE_BIBLIA = "https://raw.githubusercontent.com/seven1m/open-bibles/master/"
IDIOMAS = {
    "pt": {"nome": "portugues do Brasil", "arquivo": "por-blivre.usfx.xml",
           "voz": "pt-BR-AntonioNeural", "credito": "Bíblia Livre (BLIVRE), CC BY 3.0 BR",
           "final": "Que Deus abençoe o seu dia.", "tags": "#shorts #biblia #fé"},
    "en": {"nome": "English", "arquivo": "eng-web.usfx.xml",
           "voz": "en-US-AndrewNeural", "credito": "World English Bible (public domain)",
           "final": "May God bless your day.", "tags": "#shorts #bible #faith"},
    "es": {"nome": "español", "arquivo": "spa-rv1909.usfx.xml",
           "voz": "es-MX-JorgeNeural", "credito": "Reina-Valera 1909 (dominio público)",
           "final": "Que Dios bendiga tu día.", "tags": "#shorts #biblia #fe"},
}
# nome dos 66 livros em cada idioma (codigos USFX usados na planilha, ex.: PSA 23:1)
_NOMES = {
    "GEN": ('Gênesis', 'Genesis', 'Génesis'), "EXO": ('Êxodo', 'Exodus', 'Éxodo'), "LEV": ('Levítico', 'Leviticus', 'Levítico'),
    "NUM": ('Números', 'Numbers', 'Números'), "DEU": ('Deuteronômio', 'Deuteronomy', 'Deuteronomio'), "JOS": ('Josué', 'Joshua', 'Josué'),
    "JDG": ('Juízes', 'Judges', 'Jueces'), "RUT": ('Rute', 'Ruth', 'Rut'), "1SA": ('1 Samuel', '1 Samuel', '1 Samuel'),
    "2SA": ('2 Samuel', '2 Samuel', '2 Samuel'), "1KI": ('1 Reis', '1 Kings', '1 Reyes'), "2KI": ('2 Reis', '2 Kings', '2 Reyes'),
    "1CH": ('1 Crônicas', '1 Chronicles', '1 Crónicas'), "2CH": ('2 Crônicas', '2 Chronicles', '2 Crónicas'), "EZR": ('Esdras', 'Ezra', 'Esdras'),
    "NEH": ('Neemias', 'Nehemiah', 'Nehemías'), "EST": ('Ester', 'Esther', 'Ester'), "JOB": ('Jó', 'Job', 'Job'),
    "PSA": ('Salmos', 'Psalm', 'Salmos'), "PRO": ('Provérbios', 'Proverbs', 'Proverbios'), "ECC": ('Eclesiastes', 'Ecclesiastes', 'Eclesiastés'),
    "SNG": ('Cânticos', 'Song of Songs', 'Cantares'), "ISA": ('Isaías', 'Isaiah', 'Isaías'), "JER": ('Jeremias', 'Jeremiah', 'Jeremías'),
    "LAM": ('Lamentações', 'Lamentations', 'Lamentaciones'), "EZK": ('Ezequiel', 'Ezekiel', 'Ezequiel'), "DAN": ('Daniel', 'Daniel', 'Daniel'),
    "HOS": ('Oseias', 'Hosea', 'Oseas'), "JOL": ('Joel', 'Joel', 'Joel'), "AMO": ('Amós', 'Amos', 'Amós'),
    "OBA": ('Obadias', 'Obadiah', 'Abdías'), "JON": ('Jonas', 'Jonah', 'Jonás'), "MIC": ('Miqueias', 'Micah', 'Miqueas'),
    "NAM": ('Naum', 'Nahum', 'Nahúm'), "HAB": ('Habacuque', 'Habakkuk', 'Habacuc'), "ZEP": ('Sofonias', 'Zephaniah', 'Sofonías'),
    "HAG": ('Ageu', 'Haggai', 'Hageo'), "ZEC": ('Zacarias', 'Zechariah', 'Zacarías'), "MAL": ('Malaquias', 'Malachi', 'Malaquías'),
    "MAT": ('Mateus', 'Matthew', 'Mateo'), "MRK": ('Marcos', 'Mark', 'Marcos'), "LUK": ('Lucas', 'Luke', 'Lucas'),
    "JHN": ('João', 'John', 'Juan'), "ACT": ('Atos', 'Acts', 'Hechos'), "ROM": ('Romanos', 'Romans', 'Romanos'),
    "1CO": ('1 Coríntios', '1 Corinthians', '1 Corintios'), "2CO": ('2 Coríntios', '2 Corinthians', '2 Corintios'), "GAL": ('Gálatas', 'Galatians', 'Gálatas'),
    "EPH": ('Efésios', 'Ephesians', 'Efesios'), "PHP": ('Filipenses', 'Philippians', 'Filipenses'), "COL": ('Colossenses', 'Colossians', 'Colosenses'),
    "1TH": ('1 Tessalonicenses', '1 Thessalonians', '1 Tesalonicenses'), "2TH": ('2 Tessalonicenses', '2 Thessalonians', '2 Tesalonicenses'), "1TI": ('1 Timóteo', '1 Timothy', '1 Timoteo'),
    "2TI": ('2 Timóteo', '2 Timothy', '2 Timoteo'), "TIT": ('Tito', 'Titus', 'Tito'), "PHM": ('Filemom', 'Philemon', 'Filemón'),
    "HEB": ('Hebreus', 'Hebrews', 'Hebreos'), "JAS": ('Tiago', 'James', 'Santiago'), "1PE": ('1 Pedro', '1 Peter', '1 Pedro'),
    "2PE": ('2 Pedro', '2 Peter', '2 Pedro'), "1JN": ('1 João', '1 John', '1 Juan'), "2JN": ('2 João', '2 John', '2 Juan'),
    "3JN": ('3 João', '3 John', '3 Juan'), "JUD": ('Judas', 'Jude', 'Judas'), "REV": ('Apocalipse', 'Revelation', 'Apocalipsis'),
}
LIVROS = {c: {k: v[i] for k, v in _NOMES.items()} for i, c in enumerate(("pt", "en", "es"))}

# elementos que nao fazem parte do texto biblico (notas, titulos etc.)
IGNORAR = {"f", "x", "fe", "h", "toc", "s", "mt", "ms", "r", "id", "rem"}
SAIDA = Path("saida")

# limites de tamanho da reflexao (palavras) para manter o Short no tempo certo
PALAVRAS_MIN, PALAVRAS_MAX = 50, 70
# erros temporarios do Gemini: vale repetir; os demais (400, 403, 404...) falham na hora
STATUS_REPETIVEIS = {429, 500, 502, 503, 504}


PLANILHA_ID = os.environ.get("PLANILHA_ID", "").strip()
PLANILHA_ABA = os.environ.get("PLANILHA_ABA", "0").strip() or "0"
# status da planilha que deixam a linha na fila; qualquer outro (ex.: "pular") tira a linha
STATUS_NA_FILA = {"", "pendente"}


def carregar_lista():
    """Versiculos na ordem de publicacao: [{"ref", "tema", "categoria"}].

    Com PLANILHA_ID le a planilha do Google (compartilhada como "qualquer pessoa com o link
    pode ver"); sem ela, usa o versiculos.json do repositorio.
    """
    if not PLANILHA_ID:
        return json.loads(Path("versiculos.json").read_text(encoding="utf-8"))
    import csv
    import io
    if os.environ.get("PLANILHA_ARQUIVO"):  # so para testes locais
        texto = Path(os.environ["PLANILHA_ARQUIVO"]).read_text(encoding="utf-8")
    else:
        url = (f"https://docs.google.com/spreadsheets/d/{PLANILHA_ID}/export"
               f"?format=csv&gid={PLANILHA_ABA}")
        r = requests.get(url, timeout=60)
        if r.status_code != 200 or "text/csv" not in r.headers.get("Content-Type", ""):
            sys.exit("Nao consegui ler a planilha. Confira se ela esta compartilhada como "
                     "'Qualquer pessoa com o link: Leitor' e se PLANILHA_ID esta certo "
                     f"(resposta {r.status_code})")
        texto = r.content.decode("utf-8-sig")
    linhas = list(csv.DictReader(io.StringIO(texto)))
    if not linhas or "ref" not in linhas[0] or "tema" not in linhas[0]:
        sys.exit("A planilha precisa das colunas 'ref' e 'tema' na primeira linha")
    if "ordem" in linhas[0]:
        def ordem(l):
            try:
                return float(l["ordem"])
            except (TypeError, ValueError):
                return float("inf")
        linhas.sort(key=ordem)
    lista, vistos = [], set()
    for n, l in enumerate(linhas, start=2):
        ref = (l.get("ref") or "").strip()
        if not ref or (l.get("status") or "").strip().lower() not in STATUS_NA_FILA:
            continue
        m = re.match(r"(\S+) (\d+):(\d+)(?:-(\d+))?$", ref)
        if not m or m.group(1) not in LIVROS["pt"] or ref in vistos:
            print(f"Planilha: linha {n} ignorada ({ref!r}: formato, livro ou repetida)")
            continue
        vistos.add(ref)
        lista.append({"ref": ref, "tema": (l.get("tema") or "").strip() or "reflexao",
                      "categoria": (l.get("categoria") or "").strip()})
    print(f"Planilha: {len(lista)} versiculos na fila")
    return lista


def carregar_biblia(arquivo):
    cache = Path(".cache") / arquivo
    if not cache.exists():
        r = requests.get(BASE_BIBLIA + arquivo, timeout=120)
        r.raise_for_status()
        cache.parent.mkdir(exist_ok=True)
        cache.write_bytes(r.content)
    return ET.parse(cache).getroot()


def texto_do_versiculo(raiz, livro, capitulo, inicio, fim):
    no_livro = next((b for b in raiz.iter("book") if b.get("id") == livro), None)
    if no_livro is None:
        raise ValueError(f"livro {livro} nao encontrado")
    pos = {"c": 0, "v": 0}
    partes, achados = [], set()

    def guardar(t):
        if t and pos["c"] == capitulo and inicio <= pos["v"] <= fim:
            partes.append(t)
            achados.add(pos["v"])

    def andar(no):
        tag = no.tag
        if tag == "c":
            pos["c"], pos["v"] = int(no.get("id")), 0
        elif tag == "v":
            pos["v"] = int(re.match(r"\d+", no.get("id")).group())
        elif tag == "ve":
            pos["v"] = 0
        elif tag not in IGNORAR:
            guardar(no.text)
            for filho in no:
                andar(filho)
                guardar(filho.tail)
            if tag in ("p", "q"):
                guardar(" ")  # evita colar palavras entre linhas de poesia
            return
        # c, v, ve e ignorados: o texto depois deles e tratado pelo elemento pai

    andar(no_livro)
    if achados != set(range(inicio, fim + 1)):
        raise ValueError(f"versiculo incompleto: {livro} {capitulo}:{inicio}-{fim}")
    return re.sub(r"\s+", " ", "".join(partes)).replace("¶", "").strip()


def cota_diaria(texto):
    """429 por cota do dia (so volta amanha) x 429 por minuto (vale esperar e repetir)."""
    return any(s in texto for s in ("PerDay", "per day", "per-day", "daily"))


def gerar_reflexao(idioma, referencia, versiculo, tema):
    pedido = (
        f"Escreva em {idioma['nome']} uma reflexao crista curta sobre {referencia}: \"{versiculo}\". "
        f"Tema: {tema}. Entre {PALAVRAS_MIN} e {PALAVRAS_MAX} palavras, tom acolhedor, aplicada ao dia a dia. "
        "Respeite o contexto da passagem. Nao cite outros versiculos, nao prometa cura nem dinheiro, "
        "nao fale de politica, nao peca doacoes. "
        "Responda em JSON com as chaves 'titulo' (ate 60 caracteres) e 'reflexao'."
    )
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"{os.environ['GEMINI_MODELO']}:generateContent")
    corpo = {"contents": [{"parts": [{"text": pedido}]}],
             "generationConfig": {"responseMimeType": "application/json"}}
    erro = None
    for tentativa in range(4):
        try:
            r = requests.post(url, json=corpo, timeout=90,
                              headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            r.raise_for_status()
            dados = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            return dados["titulo"].strip(), dados["reflexao"].strip()
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 429 and cota_diaria(e.response.text):
                raise RuntimeError(f"Gemini sem cota hoje para {os.environ['GEMINI_MODELO']}")
            if e.response is None or e.response.status_code not in STATUS_REPETIVEIS:
                # chave invalida, modelo errado etc.: repetir nao adianta
                raise RuntimeError(f"Gemini recusou a chamada: {e}")
            erro = e
            time.sleep(20 * (tentativa + 1))
        except (requests.RequestException, KeyError, ValueError, IndexError) as e:
            erro = e
            time.sleep(20 * (tentativa + 1))
    raise RuntimeError(f"Gemini falhou: {erro}")


async def narrar(texto, voz, destino):
    import edge_tts

    palavras = []
    com = edge_tts.Communicate(texto, voz, rate="-12%", pitch="-8Hz", boundary="WordBoundary")
    with open(destino, "wb") as audio:
        async for parte in com.stream():
            if parte["type"] == "audio":
                audio.write(parte["data"])
            elif parte["type"] == "WordBoundary":
                ini = parte["offset"] / 1e7
                palavras.append((ini, ini + parte["duration"] / 1e7, parte["text"]))
    if not palavras:
        raise RuntimeError("narracao sem marcacao de tempo")
    return palavras


def tempo(s):
    cs = int(round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def criar_legenda(palavras, referencia, destino):
    linhas = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, "
        "Outline, Shadow, Alignment, MarginL, MarginR, MarginV",
        "Style: Fala,Montserrat ExtraBold,78,&H00FFFFFF,&H00000000,&H64000000,-1,1,5,2,5,120,160,0",
        "Style: Ref,Montserrat ExtraBold,54,&H0000D7FF,&H00000000,&H64000000,-1,1,4,1,8,100,100,260", "",
        "[Events]", "Format: Layer, Start, End, Style, Text",
        f"Dialogue: 0,0:00:00.00,{tempo(palavras[-1][1] + 1)},Ref,{referencia}",
    ]
    blocos = [palavras[i:i + 4] for i in range(0, len(palavras), 4)]
    for i, bloco in enumerate(blocos):
        fim = blocos[i + 1][0][0] if i + 1 < len(blocos) else bloco[-1][1] + 1
        texto = " ".join(p[2] for p in bloco).replace("{", "").replace("}", "")
        linhas.append(f"Dialogue: 1,{tempo(bloco[0][0])},{tempo(fim)},Fala,{texto}")
    Path(destino).write_text("\n".join(linhas), encoding="utf-8")


def baixar_fundo(destino):
    chave = os.environ.get("PIXABAY_KEY")
    if not chave:
        return False
    try:
        busca = random.choice(["sky clouds", "mountains sunrise", "ocean waves", "forest light",
                               "wheat field", "river nature", "stars night"])
        r = requests.get("https://pixabay.com/api/videos/", timeout=60,
                         params={"key": chave, "q": busca, "safesearch": "true", "per_page": 50})
        r.raise_for_status()
        v = random.choice(r.json()["hits"])["videos"]
        link = (v.get("medium") or v["small"])["url"]
        with requests.get(link, stream=True, timeout=120) as d:
            d.raise_for_status()
            with open(destino, "wb") as f:
                for pedaco in d.iter_content(1 << 20):
                    f.write(pedaco)
        return True
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        print(f"Sem fundo do Pixabay ({type(e).__name__}), usando degrade")
        return False


def montar_video(duracao):
    if baixar_fundo(SAIDA / "fundo.mp4"):
        entrada = ["-stream_loop", "-1", "-i", "fundo.mp4"]
        filtro = ("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                  "eq=brightness=-0.15,")
    else:
        cores = random.choice([("0x0f2027", "0x2c5364"), ("0x42275a", "0x734b6d"), ("0x141e30", "0x243b55")])
        entrada = ["-f", "lavfi", "-i", f"gradients=s=1080x1920:c0={cores[0]}:c1={cores[1]}:speed=0.01"]
        filtro = ""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", *entrada, "-i", "voz.mp3",
         "-vf", filtro + "fps=30,ass=legenda.ass,format=yuv420p",
         "-map", "0:v", "-map", "1:a", "-t", f"{duracao:.2f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k",
         "-movflags", "+faststart", "video.mp4"],
        check=True, cwd=SAIDA)
    return SAIDA / "video.mp4"


def publicar(video, titulo, descricao, canal):
    r = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    r.raise_for_status()
    auth = {"Authorization": f"Bearer {r.json()['access_token']}"}
    meta = {
        "snippet": {"title": titulo[:100], "description": descricao, "categoryId": "22",
                    "defaultLanguage": canal, "defaultAudioLanguage": canal},
        "status": {"privacyStatus": os.environ.get("PRIVACIDADE", "private"),
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
    }
    inicio = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={**auth, "X-Upload-Content-Type": "video/mp4"}, json=meta, timeout=60)
    if not inicio.ok:
        sys.exit(f"YouTube recusou ({inicio.status_code}): {inicio.text}")
    with open(video, "rb") as f:
        envio = requests.put(inicio.headers["Location"], data=f,
                             headers={**auth, "Content-Type": "video/mp4"}, timeout=600)
    envio.raise_for_status()
    return envio.json()["id"]


def main():
    canal = os.environ["CANAL"]
    so = os.environ.get("SO_CANAL", "todos")
    modo = os.environ.get("MODO", "testar")
    if so not in ("todos", canal):
        return print(f"Canal {canal} nao selecionado")
    segredos = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
    faltam = [s for s in segredos if not os.environ.get(s)]
    if modo == "publicar" and faltam:
        sys.exit(f"Canal {canal}: faltam os segredos {', '.join(f'YT_{canal.upper()}{s[2:]}' for s in faltam)} "
                 "(Settings > Secrets and variables > Actions)")
    for s in ("GEMINI_API_KEY", "GEMINI_MODELO"):
        if not os.environ.get(s):
            sys.exit(f"Falta o segredo ou variavel {s}")

    idioma = IDIOMAS[canal]
    lista = carregar_lista()
    arq_estado = Path("estado") / f"{canal}.json"
    usados = json.loads(arq_estado.read_text()) if arq_estado.exists() else []
    pendentes = [v for v in lista if v["ref"] not in usados]
    if not pendentes:
        sys.exit("Todos os versiculos foram usados. Acrescente novas linhas na planilha")
    item = pendentes[0]
    print(f"Versiculo: {item['ref']} | {item.get('categoria') or '-'} | {item['tema']}")

    livro, cap, versos = re.match(r"(\S+) (\d+):([\d-]+)$", item["ref"]).groups()
    ini, _, fim = versos.partition("-")
    versiculo = texto_do_versiculo(carregar_biblia(idioma["arquivo"]), livro, int(cap),
                                   int(ini), int(fim or ini))
    referencia = f"{LIVROS[canal][livro]} {cap}:{versos}"

    # ate 3 tentativas para a reflexao ficar no tamanho certo
    for _ in range(3):
        titulo, reflexao = gerar_reflexao(idioma, referencia, versiculo, item["tema"])
        if PALAVRAS_MIN <= len(reflexao.split()) <= PALAVRAS_MAX:
            break
    else:
        sys.exit(f"Reflexao fora de {PALAVRAS_MIN}-{PALAVRAS_MAX} palavras apos 3 tentativas "
                 f"(ultima: {len(reflexao.split())})")

    SAIDA.mkdir(exist_ok=True)
    fala = f"{versiculo} {reflexao} {idioma['final']}"
    palavras = asyncio.run(narrar(fala, idioma["voz"], SAIDA / "voz.mp3"))
    criar_legenda(palavras, referencia, SAIDA / "legenda.ass")
    video = montar_video(palavras[-1][1] + 1)

    descricao = f"{referencia}\n\"{versiculo}\"\n\n{reflexao}\n\n{idioma['credito']}\n{idioma['tags']}"
    descricao = descricao.replace("<", "").replace(">", "")
    (SAIDA / "texto.txt").write_text(f"{titulo}\n\n{descricao}", encoding="utf-8")
    if modo != "publicar":
        return print("Teste concluido: baixe o video nos artefatos da execucao")

    video_id = publicar(video, f"{titulo} | {referencia}".replace("<", "").replace(">", ""),
                        descricao, canal)
    arq_estado.parent.mkdir(exist_ok=True)
    arq_estado.write_text(json.dumps(usados + [item["ref"]], indent=1))
    print(f"Publicado: https://youtube.com/shorts/{video_id}")


if __name__ == "__main__":
    main()
