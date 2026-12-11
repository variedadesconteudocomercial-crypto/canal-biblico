"""Confere se cada referencia da lista existe nas tres Biblias (pt, en, es).

Com PLANILHA_ID confere a planilha do Google (so leitura: corrija la o que aparecer no relatorio).
Sem ela, junta novos_versiculos.json ao versiculos.json e, com REMOVER=sim, regrava o
versiculos.json ja mesclado e sem as referencias invalidas.
Gera relatorio_versiculos.txt com o resultado.
"""
import json
import os
import re
import sys
from pathlib import Path

import pipeline as p

LIMITE_CARACTERES = 450  # versiculos mais longos que isso deixam o Short comprido


def main():
    planilha = bool(p.PLANILHA_ID)
    lista = p.carregar_lista()
    mesclados = 0
    arq_novos = Path("novos_versiculos.json")
    if not planilha and arq_novos.exists():
        existentes = {i.get("ref") for i in lista}
        for item in json.loads(arq_novos.read_text(encoding="utf-8")):
            if item.get("ref") not in existentes:
                lista.append(item)
                existentes.add(item.get("ref"))
                mesclados += 1

    biblias = {c: p.carregar_biblia(i["arquivo"]) for c, i in p.IDIOMAS.items()}
    validos, invalidos, longos, vistos = [], [], [], set()

    for item in lista:
        ref = item.get("ref", "")
        m = re.match(r"(\S+) (\d+):([\d-]+)$", ref)
        if not m:
            invalidos.append(f"{ref}: formato invalido")
            continue
        if ref in vistos:
            invalidos.append(f"{ref}: repetido na lista")
            continue
        livro, cap, versos = m.groups()
        ini, _, fim = versos.partition("-")
        if livro not in p.LIVROS["pt"]:
            invalidos.append(f"{ref}: livro fora do dicionario LIVROS do pipeline.py")
            continue
        falhas, maior = [], 0
        for canal, raiz in biblias.items():
            try:
                texto = p.texto_do_versiculo(raiz, livro, int(cap), int(ini), int(fim or ini))
                maior = max(maior, len(texto))
            except Exception as e:
                falhas.append(f"{canal} ({type(e).__name__})")
        if falhas:
            invalidos.append(f"{ref}: nao encontrado em {', '.join(falhas)}")
            continue
        vistos.add(ref)
        validos.append(item)
        if maior > LIMITE_CARACTERES:
            longos.append(f"{ref}: {maior} caracteres")

    linhas = [f"Novos mesclados de novos_versiculos.json: {mesclados}",
              f"Total na lista: {len(lista)}", f"Validos: {len(validos)}",
              f"Invalidos: {len(invalidos)}", f"Longos (aviso): {len(longos)}", ""]
    if invalidos:
        linhas += ["== INVALIDOS =="] + invalidos + [""]
    if longos:
        linhas += ["== LONGOS (nao removidos) =="] + longos
    relatorio = "\n".join(linhas)
    Path("relatorio_versiculos.txt").write_text(relatorio, encoding="utf-8")
    print(relatorio)

    if planilha:
        if invalidos:
            sys.exit("\nCorrija ou marque como 'pular' na planilha as referencias invalidas acima")
    elif os.environ.get("REMOVER") == "sim" and (invalidos or mesclados):
        Path("versiculos.json").write_text(
            json.dumps(validos, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nversiculos.json regravado com {len(validos)} itens")
    elif mesclados or invalidos:
        print("\nModo teste: nada foi alterado. Rode de novo com 'sim' para aplicar.")


if __name__ == "__main__":
    main()
