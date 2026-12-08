"""Ajustes sobre o pipeline.py: legenda maior, quebra por frase e modelos reserva."""
import os
import re
from pathlib import Path

import pipeline as p

narrar_base, legenda_base, reflexao_base = p.narrar, p.criar_legenda, p.gerar_reflexao
RESERVAS = ["gemini-3.5-flash-lite", "gemini-flash-latest", "gemini-3.1-flash-lite"]


def pontuar(texto, palavras):
    """A narracao devolve as palavras sem pontuacao; recupera do texto original."""
    saida, pos = [], 0
    for ini, fim, palavra in palavras:
        i = texto.find(palavra, pos)
        if i >= 0:
            pos = i + len(palavra)
            sinal = re.match(r"[\"'”’)]*([.,;:!?…])", texto[pos:])
            if sinal:
                palavra += sinal.group(1)
        saida.append((ini, fim, palavra))
    return saida


async def narrar(texto, voz, destino):
    return pontuar(texto, await narrar_base(texto, voz, destino))


def criar_legenda(palavras, referencia, destino):
    legenda_base(palavras, referencia, destino)
    arq = Path(destino)
    linhas = [l for l in arq.read_text(encoding="utf-8").split("\n") if not l.startswith("Dialogue: 1,")]
    linhas = [l.replace("ExtraBold,78,", "ExtraBold,100,") for l in linhas]
    blocos, atual = [], []
    for palavra in palavras:
        atual.append(palavra)
        fim_frase = palavra[2][-1] in ".!?…"
        pausa = palavra[2][-1] in ",;:" and len(atual) >= 2
        if fim_frase or pausa or len(atual) == 3:
            blocos.append(atual)
            atual = []
    if atual:
        blocos.append(atual)
    for i, bloco in enumerate(blocos):
        fim = blocos[i + 1][0][0] if i + 1 < len(blocos) else bloco[-1][1] + 1
        texto = " ".join(x[2] for x in bloco).replace("{", "").replace("}", "")
        linhas.append(f"Dialogue: 1,{p.tempo(bloco[0][0])},{p.tempo(fim)},Fala,{texto}")
    arq.write_text("\n".join(linhas), encoding="utf-8")


def gerar_reflexao(*dados):
    erro = None
    for modelo in dict.fromkeys([os.environ["GEMINI_MODELO"], *RESERVAS]):
        os.environ["GEMINI_MODELO"] = modelo
        try:
            return reflexao_base(*dados)
        except RuntimeError as e:
            erro = e
            print(f"Modelo {modelo} falhou, tentando o proximo")
    raise erro


p.narrar, p.criar_legenda, p.gerar_reflexao = narrar, criar_legenda, gerar_reflexao

if __name__ == "__main__":
    p.main()
