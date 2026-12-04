"""Agente de Narração: lê roteiros/*.json e gera áudios MP3 via ElevenLabs.

Uso:
    python agente_narracao.py            # gera os áudios que ainda não existem
    python agente_narracao.py --dry-run  # só valida o limite de caracteres
"""
import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ROTEIROS_DIR = BASE_DIR / "roteiros"
AUDIO_DIR = BASE_DIR / "midia_gerada" / "audio"
CAMPO_NARRACAO = "texto_narracao_elevenlabs"

LIMITE_MENSAL_CHARS = 10_000  # plano gratuito ElevenLabs
MARGEM_SEGURANCA = 500        # evita encostar no limite
VOICE_ID_PADRAO = "pNInz6obpgDQGcFmaJgB"  # "Adam"; troque via ELEVENLABS_VOICE_ID
MODEL_ID = "eleven_multilingual_v2"       # suporta pt-BR
API_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
TENTATIVAS = 3

log = logging.getLogger("agente_narracao")


class LimiteExcedido(Exception):
    pass


def carregar_narracoes(pasta: Path = ROTEIROS_DIR) -> list[tuple[int, str]]:
    """Retorna [(numero_sequencial, texto)] ordenado por nome de arquivo."""
    itens = []
    for i, arq in enumerate(sorted(pasta.glob("*.json")), start=1):
        with open(arq, encoding="utf-8") as f:
            dados = json.load(f)
        texto = (dados.get(CAMPO_NARRACAO) or "").strip()
        if not texto:
            log.warning("%s sem campo %s; ignorado", arq.name, CAMPO_NARRACAO)
            continue
        itens.append((i, texto))
    return itens


def validar_limite(textos: list[str], limite: int = LIMITE_MENSAL_CHARS,
                   margem: int = MARGEM_SEGURANCA) -> int:
    """Levanta LimiteExcedido se o total de caracteres passar do limite."""
    total = sum(len(t) for t in textos)
    if total > limite - margem:
        raise LimiteExcedido(
            f"{total} caracteres excedem o limite seguro de {limite - margem} "
            f"({limite} do plano gratuito - margem {margem})."
        )
    return total


def gerar_audio(texto: str, api_key: str, voice_id: str, session=requests) -> bytes:
    """Chama a API da ElevenLabs com retry simples para erros transitórios."""
    url = API_URL.format(voice_id=voice_id)
    headers = {"xi-api-key": api_key, "Accept": "audio/mpeg",
               "Content-Type": "application/json"}
    corpo = {"text": texto, "model_id": MODEL_ID,
             "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}
    ultimo_erro = None
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = session.post(url, headers=headers, json=corpo, timeout=60)
            if r.status_code == 200:
                return r.content
            if r.status_code in (401, 403, 422):  # erro definitivo, não repetir
                raise RuntimeError(f"ElevenLabs HTTP {r.status_code}: {r.text[:200]}")
            ultimo_erro = f"HTTP {r.status_code}: {r.text[:200]}"
        except requests.RequestException as e:
            ultimo_erro = str(e)
        log.warning("Tentativa %d/%d falhou: %s", tentativa, TENTATIVAS, ultimo_erro)
        time.sleep(2 ** tentativa)
    raise RuntimeError(f"Falha após {TENTATIVAS} tentativas: {ultimo_erro}")


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="só valida o limite")
    args = ap.parse_args(argv)

    load_dotenv()
    narracoes = carregar_narracoes()
    if not narracoes:
        log.error("Nenhum roteiro encontrado em %s", ROTEIROS_DIR)
        return 1

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    pendentes = [(n, t) for n, t in narracoes
                 if not (AUDIO_DIR / f"reels_{n:02d}.mp3").exists()]
    try:
        total = validar_limite([t for _, t in pendentes])
    except LimiteExcedido as e:
        log.error(str(e))
        return 1
    log.info("%d áudio(s) pendente(s), %d caracteres.", len(pendentes), total)
    if args.dry_run or not pendentes:
        return 0

    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        log.error("ELEVENLABS_API_KEY não definida (.env ou variáveis da Railway).")
        return 1
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", VOICE_ID_PADRAO)

    falhas = 0
    for n, texto in pendentes:
        destino = AUDIO_DIR / f"reels_{n:02d}.mp3"
        try:
            destino.write_bytes(gerar_audio(texto, api_key, voice_id))
            log.info("Salvo %s", destino.relative_to(BASE_DIR))
        except Exception as e:  # segue para o próximo roteiro
            falhas += 1
            log.error("reels_%02d falhou: %s", n, e)
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
