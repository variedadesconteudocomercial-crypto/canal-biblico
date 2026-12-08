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
LIVROS = {
    "pt": {"JOS": "Josué", "PSA": "Salmos", "PRO": "Provérbios", "ECC": "Eclesiastes", "ISA": "Isaías",
           "JER": "Jeremias", "LAM": "Lamentações", "MIC": "Miqueias", "NAM": "Naum", "MAT": "Mateus",
           "JHN": "João", "ROM": "Romanos", "1CO": "1 Coríntios", "2CO": "2 Coríntios", "GAL": "Gálatas",
           "EPH": "Efésios", "PHP": "Filipenses", "COL": "Colossenses", "1TH": "1 Tessalonicenses",
           "2TI": "2 Timóteo", "HEB": "Hebreus", "JAS": "Tiago", "1PE": "1 Pedro", "1JN": "1 João",
           "REV": "Apocalipse"},
    "en": {"JOS": "Joshua", "PSA": "Psalm", "PRO": "Proverbs", "ECC": "Ecclesiastes", "ISA": "Isaiah",
           "JER": "Jeremiah", "LAM": "Lamentations", "MIC": "Micah", "NAM": "Nahum", "MAT": "Matthew",
           "JHN": "John", "ROM": "Romans", "1CO": "1 Corinthians", "2CO": "2 Corinthians",
           "GAL": "Galatians", "EPH": "Ephesians", "PHP": "Philippians", "COL": "Colossians",
           "1TH": "1 Thessalonians", "2TI": "2 Timothy", "HEB": "Hebrews", "JAS": "James",
           "1PE": "1 Peter", "1JN": "1 John", "REV": "Revelation"},
    "es": {"JOS": "Josué", "PSA": "Salmos", "PRO": "Proverbios", "ECC": "Eclesiastés", "ISA": "Isaías",
           "JER": "Jeremías", "LAM": "Lamentaciones", "MIC": "Miqueas", "NAM": "Nahúm", "MAT": "Mateo",
           "JHN": "Juan", "ROM": "Romanos", "1CO": "1 Corintios", "2CO": "2 Corintios", "GAL": "Gálatas",
           "EPH": "Efesios", "PHP": "Filipenses", "COL": "Colosenses", "1TH": "1 Tesalonicenses",
           "2TI": "2 Timoteo", "HEB": "Hebreos", "JAS": "Santiago", "1PE": "1 Pedro", "1JN": "1 Juan",
           "REV": "Apocalipsis"},
}
# elementos que nao fazem parte do texto biblico (notas, titulos etc.)
IGNORAR = {"f", "x", "fe", "h", "toc", "s", "mt", "ms", "r", "id", "rem"}
SAIDA = Path("saida")

# limites de tamanho da reflexao (palavras) para manter o Short no tempo certo
PALAVRAS_MIN, PALAVRAS_MAX = 50, 70
# erros temporarios do Gemini: vale repetir; os demais (400, 403, 404...) falham na hora
STATUS_REPETIVEIS = {429, 500, 502, 503, 504}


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
    com = edge_tts.Communicate(texto, voz, rate="-5%", boundary="WordBoundary")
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
    inicio.raise_for_status()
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
    if modo == "publicar" and not all(os.environ.get(s) for s in segredos):
        return print(f"Canal {canal} sem segredos do YouTube, pulando")
    for s in ("GEMINI_API_KEY", "GEMINI_MODELO"):
        if not os.environ.get(s):
            sys.exit(f"Falta o segredo ou variavel {s}")

    idioma = IDIOMAS[canal]
    lista = json.loads(Path("versiculos.json").read_text(encoding="utf-8"))
    arq_estado = Path("estado") / f"{canal}.json"
    usados = json.loads(arq_estado.read_text()) if arq_estado.exists() else []
    pendentes = [v for v in lista if v["ref"] not in usados]
    if not pendentes:
        sys.exit("Todos os versiculos foram usados. Acrescente novos em versiculos.json")
    item = pendentes[0]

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
