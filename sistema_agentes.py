#!/usr/bin/env python3
"""Sistema unificado de 13 agentes de Instagram (perfil Dark: motivação, fitness, culinária).

Sem LLM pago: tudo é regra, template e heurística em Python. Onde falta criatividade,
a saída traz `claude_preenche` (campos que o Claude do projeto completa) e, opcionalmente,
`--llm` liga um hook de API (DESLIGADO por padrão; veja `chamar_llm_opcional`).

Agentes sem acesso ao Instagram (viral, comment, reply, audit) trabalham sobre arquivos
JSON/CSV de entrada. Cada saída deles traz `"fonte": "arquivo_de_entrada"`.

Uso:
    python sistema_agentes.py ig-reel 001
    python sistema_agentes.py /ig-caption 003
    python sistema_agentes.py --lista
    python sistema_agentes.py ig-audit --entrada posts.csv --saida relatorio.json
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROTEIROS_DIR = BASE_DIR / "roteiros"
ESTILO_DARK = "Dark Aesthetic, low-lighting, cinematic, slow-motion, moody, high contrast"
PALAVRAS_POR_SEGUNDO = 2.6  # ritmo de narração em pt-BR

# --------------------------------------------------------------------------- utilidades


def carregar_roteiros(pasta: Path = ROTEIROS_DIR) -> list[dict]:
    return [json.loads(a.read_text(encoding="utf-8")) for a in sorted(pasta.glob("*.json"))]


def obter_roteiro(id_: str | None, pasta: Path = ROTEIROS_DIR) -> dict:
    roteiros = carregar_roteiros(pasta)
    if not roteiros:
        raise SystemExit(f"Nenhum roteiro em {pasta}")
    if id_ is None:
        return roteiros[0]
    for r in roteiros:
        if r["id"] == str(id_).zfill(3) or r["id"] == str(id_):
            return r
    raise SystemExit(f"Roteiro '{id_}' não encontrado")


def ler_tabela(caminho: str | Path) -> list[dict]:
    """Lê JSON (lista de objetos) ou CSV. Números viram int/float quando possível."""
    p = Path(caminho)
    if not p.exists():
        raise SystemExit(f"Arquivo de entrada não existe: {p}")
    if p.suffix.lower() == ".json":
        dados = json.loads(p.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else dados.get("itens", [dados])
    with p.open(encoding="utf-8", newline="") as f:
        linhas = list(csv.DictReader(f))
    for l in linhas:
        for k, v in list(l.items()):
            try:
                l[k] = int(v)
            except (TypeError, ValueError):
                try:
                    l[k] = float(v)
                except (TypeError, ValueError):
                    pass
    return linhas


def frases(texto: str) -> list[str]:
    return [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto.strip()) if f.strip()]


def n_palavras(t: str) -> int:
    return len(re.findall(r"\w+", t, flags=re.UNICODE))


def prompt_dark(cena: str) -> str:
    return f"{cena} Style: {ESTILO_DARK}."


def pacote(titulo: str, gancho: str, narracao: str, prompts: list[str], legenda: str, **extra) -> dict:
    """Formato padrão de saída (Diretrizes do projeto): conteúdo pt-BR, prompts em inglês."""
    return {
        "titulo_interno": titulo,
        "gancho_tela": gancho,
        "texto_narracao_elevenlabs": narracao,
        "prompt_video_ia_en": prompts,
        "legenda_instagram": legenda,
        **extra,
    }


def chamar_llm_opcional(prompt: str) -> str | None:
    """Hook OPCIONAL e desligado por padrão (exige `--llm` e USAR_LLM=1). Não implementado
    de propósito: o projeto não usa API paga. Plugue aqui um provedor se quiser."""
    if os.getenv("USAR_LLM") != "1":
        return None
    return None


NOTA_SEM_INSTAGRAM = "Sem acesso ao Instagram: análise feita só sobre o arquivo de entrada."

# --------------------------------------------------------------------------- 1. /ig-viral


def _metricas(p: dict) -> dict:
    views = p.get("views") or p.get("alcance") or 0
    return {
        "views": views,
        "engajamento": (p.get("likes", 0) + p.get("comentarios", p.get("comments", 0))
                        + 2 * p.get("compartilhamentos", p.get("shares", 0))
                        + 2 * p.get("salvos", p.get("saves", 0))),
    }


def estrutura_de_texto(texto: str) -> dict:
    fs = frases(texto)
    abertura = fs[0] if fs else ""
    tipo = ("pergunta" if abertura.endswith("?") else
            "numero" if re.search(r"\d", abertura) else
            "negacao/choque" if re.match(r"(?i)(ningu[eé]m|pare|nunca|n[aã]o)", abertura) else "afirmacao")
    return {"gancho": abertura, "tipo_gancho": tipo, "frases": len(fs), "palavras": n_palavras(texto),
            "duracao_estimada_s": round(n_palavras(texto) / PALAVRAS_POR_SEGUNDO),
            "tem_cta": bool(re.search(r"(?i)(salve|comente|compartilhe|siga|envie|manda)", texto))}


def ig_viral(entrada: str | None = None, fator: float = 1.5) -> dict:
    """Entrada: JSON/CSV com posts do nicho (views, likes, comentarios, compartilhamentos,
    salvos, legenda/transcricao). Sem arquivo, analisa os nossos roteiros como referência."""
    if entrada:
        posts, fonte = ler_tabela(entrada), "arquivo_de_entrada"
        for p in posts:
            p["_texto"] = p.get("transcricao") or p.get("legenda") or ""
    else:
        posts = [{"id": r["id"], "views": 0, "_texto": r["texto_narracao_elevenlabs"]} for r in carregar_roteiros()]
        fonte = "roteiros_proprios (sem dados de views)"
    views = [_metricas(p)["views"] for p in posts]
    media = statistics.mean(views) if views and any(views) else 0
    virais = [p for p in posts if media and _metricas(p)["views"] >= fator * media]
    base = virais or ([] if media else posts)
    estruturas = [{"id": p.get("id"), "views": _metricas(p)["views"], **estrutura_de_texto(p["_texto"])} for p in base]
    tipos = Counter(e["tipo_gancho"] for e in estruturas)
    return {"agente": "ig-viral", "fonte": fonte, "aviso": NOTA_SEM_INSTAGRAM,
            "media_views": round(media), "limiar_viral": round(fator * media),
            "total_posts": len(posts), "virais": len(virais), "estruturas": estruturas,
            "padrao_dominante": tipos.most_common(1)[0][0] if tipos else None,
            "receita": "Replique o tipo de gancho dominante, duração mediana e CTA dos virais." if virais else
                       "Nenhum post acima da média; forneça mais dados."}

# --------------------------------------------------------------------------- 2. /ig-reel

FORMULAS_GANCHO = [
    ("Acusação direta", "Você está {erro}. E ninguém te avisou.", 9),
    ("Contraste/quebra de padrão", "Todo mundo faz {x}. Quem muda de verdade faz o oposto.", 8),
    ("Prazo + promessa", "Em 30 dias, {resultado}. Mas só se você parar de {erro}.", 8),
    ("Pergunta de identificação", "Você também {dor}?", 7),
]


def ganchos_reel(roteiro: dict) -> list[dict]:
    texto = roteiro["texto_narracao_elevenlabs"]
    primeira = frases(texto)[0]
    tema = roteiro["gancho_tela"].lower()
    dor = {"motivacao": "acorda sem vontade e deixa pra amanhã",
           "fitness": "treina e não vê resultado",
           "culinaria": "come \"saudável\" e continua sem energia"}.get(roteiro.get("nicho", ""), "adia o que importa")
    ops = [{"formula": "Gancho original do roteiro", "gancho": primeira, "nota": 8}]
    for nome, tpl, nota in FORMULAS_GANCHO:
        ops.append({"formula": nome, "gancho": tpl.format(erro="se enganando", x=tema, resultado="o espelho muda", dor=dor),
                    "nota": nota})
    ops.sort(key=lambda o: -o["nota"])
    return ops[:3]


def ig_reel(id_: str | None = None) -> dict:
    r = obter_roteiro(id_)
    fs = frases(r["texto_narracao_elevenlabs"])
    cenas, t = [], 0.0
    for i, f in enumerate(fs):
        d = max(1.5, n_palavras(f) / PALAVRAS_POR_SEGUNDO)
        cenas.append({"cena": i + 1, "inicio_s": round(t, 1), "fim_s": round(t + d, 1), "fala": f,
                      "visual_en": r["prompt_video_ia_en"][min(i * len(r["prompt_video_ia_en"]) // len(fs),
                                                                len(r["prompt_video_ia_en"]) - 1)]})
        t += d
    avisos = []
    if t > 45:
        avisos.append(f"Duração {t:.0f}s passa de 45s: risco de queda no meio. Corte frases.")
    if cenas and cenas[0]["fim_s"] > 4:
        avisos.append("Primeira frase longa (>4s): gancho demora. Encurte.")
    for c in cenas:
        if c["fim_s"] - c["inicio_s"] > 6:
            avisos.append(f"Cena {c['cena']} ({c['inicio_s']}s-{c['fim_s']}s) passa de 6s: ponto de queda, adicione corte.")
    if not re.search(r"(?i)(salve|comente|compartilhe|siga|envie)", fs[-1]):
        avisos.append("CTA ausente na última frase.")
    if t >= 5:
        marc = [c for c in cenas if c["inicio_s"] <= 5 < c["fim_s"]]
        avisos.append(f"Ponto crítico em 3s e 5s: o gancho precisa entregar a promessa até {marc[0]['fim_s'] if marc else 5}s.")
    return pacote(r["titulo_interno"], r["gancho_tela"], r["texto_narracao_elevenlabs"], r["prompt_video_ia_en"],
                  r["legenda_instagram"], agente="ig-reel", ganchos=ganchos_reel(r), cenas=cenas,
                  duracao_estimada_s=round(t), avisos_queda=avisos or ["Sem pontos de queda evidentes."])

# --------------------------------------------------------------------------- 3. /ig-caption

PALAVRAS_CHAVE = {
    "motivacao": ["disciplina", "motivação", "mentalidade", "foco", "hábitos", "rotina"],
    "fitness": ["treino em casa", "hipertrofia", "emagrecer", "treino", "musculação", "resultado"],
    "culinaria": ["receita fit", "comida saudável", "marmita", "low carb", "proteína", "emagrecimento"],
}


def revisar_legenda(txt: str) -> list[str]:
    ap = []
    if "  " in txt:
        ap.append("Espaços duplos.")
    if txt.count("—") + txt.count("–") > 1:
        ap.append("Travessões em excesso (cara de IA).")
    if len(re.findall(r"#\w+", txt)) > 8:
        ap.append("Hashtags demais; use 3 a 8.")
    if not re.search(r"(?i)(comente|salve|compartilhe|envie|siga)", txt):
        ap.append("Sem CTA.")
    if len(txt) > 2200:
        ap.append("Passa de 2200 caracteres.")
    return ap


def ig_caption(id_: str | None = None) -> dict:
    r = obter_roteiro(id_)
    leg = r["legenda_instagram"]
    corpo = leg.strip()
    chaves = PALAVRAS_CHAVE.get(r.get("nicho", ""), PALAVRAS_CHAVE["motivacao"])
    if not any(k in corpo[:125].lower() for k in chaves):
        corpo = f"{chaves[0].capitalize()}: {corpo}"
    gancho = corpo[:125]
    if len(corpo) > 125:
        gancho = gancho.rsplit(" ", 1)[0]
    kw_no_gancho = [k for k in chaves if k in gancho.lower()]
    novo = corpo
    tags = " ".join(r.get("hashtags", [])[:8])
    final = (novo.strip() + "\n\n" + tags).strip()
    return pacote(r["titulo_interno"], r["gancho_tela"], r["texto_narracao_elevenlabs"], r["prompt_video_ia_en"], final,
                  agente="ig-caption", antes_do_mais=gancho[:125], tamanho_antes_do_mais=len(gancho[:125]),
                  palavras_chave_busca=chaves, palavras_chave_no_gancho=kw_no_gancho,
                  correcoes=revisar_legenda(leg) or ["Nenhuma correção necessária."])

# --------------------------------------------------------------------------- 4. /ig-carousel


def ig_carousel(id_: str | None = None) -> dict:
    r = obter_roteiro(id_)
    fs = frases(r["texto_narracao_elevenlabs"])
    miolo = fs[1:-1] or fs
    por_lamina = max(1, -(-len(miolo) // 6))
    laminas = [{"n": 1, "papel": "Capa de retenção", "tamanho": "1080x1350", "texto": r["gancho_tela"],
                "design": "Texto gigante branco sobre fundo preto, uma única palavra em destaque vermelha; seta 'deslize →'."}]
    for i in range(0, len(miolo), por_lamina):
        laminas.append({"n": len(laminas) + 1, "papel": "Conteúdo", "tamanho": "1080x1350",
                        "texto": " ".join(miolo[i:i + por_lamina]), "design": "Máx. 25 palavras, fonte grande, margem 80px."})
    laminas.append({"n": len(laminas) + 1, "papel": "CTA", "tamanho": "1080x1350", "texto": fs[-1],
                    "design": "Fundo da capa repetido; peça salvar e compartilhar."})
    prompts = [prompt_dark(f"Slide {l['n']} background, 4:5 vertical 1080x1350, empty negative space for text, "
                           "single moody light beam, fitness motif.") for l in laminas]
    return pacote(r["titulo_interno"], r["gancho_tela"], "\n".join(l["texto"] for l in laminas), prompts,
                  r["legenda_instagram"], agente="ig-carousel", formato="1080x1350", laminas=laminas,
                  dica_capa="Capa decide a retenção: promessa clara + curiosidade em até 6 palavras.")

# --------------------------------------------------------------------------- 5. /ig-story


def ig_story(id_: str | None = None) -> dict:
    r = obter_roteiro(id_)
    tema = r["gancho_tela"].capitalize()
    seq = [
        {"n": 1, "horario": "09h", "figurinha": "enquete", "texto": f"{tema}. Você já passou por isso?", "opcoes": ["Sim", "Todo dia"], "objetivo": "aquecer"},
        {"n": 2, "horario": "12h", "figurinha": "caixinha", "texto": "Qual sua maior trava hoje? Responde aqui.", "objetivo": "gerar dados"},
        {"n": 3, "horario": "15h", "figurinha": "quiz", "texto": "Qual hábito mais separa quem muda de quem desiste?", "opcoes": ["Constância", "Motivação"], "objetivo": "engajar"},
        {"n": 4, "horario": "19h", "figurinha": "link/reel", "texto": f"Novo Reels: {r['titulo_interno']}. Vai lá ver.", "objetivo": "tráfego para o Reels"},
        {"n": 5, "horario": "21h", "figurinha": "palavra-chave DM", "texto": "Me manda 'DISCIPLINA' no direct e eu te envio o plano.", "objetivo": "levar ao direct"},
    ]
    prompts = [prompt_dark(f"Story {s['n']} vertical 9:16 background, dark textured wall, single rim light, space for sticker.") for s in seq]
    return pacote(r["titulo_interno"], r["gancho_tela"], " | ".join(s["texto"] for s in seq), prompts,
                  f"Sequência de 5 stories para '{r['titulo_interno']}'.", agente="ig-story", sequencia=seq)

# --------------------------------------------------------------------------- 6. /ig-profile

CRITERIOS_PERFIL = [
    ("nome_com_palavra_chave", 15, "Nome do perfil com palavra-chave do nicho"),
    ("bio_promessa", 20, "Bio diz quem ajuda e qual resultado"),
    ("bio_cta", 10, "Bio com chamada para ação"),
    ("link", 10, "Link na bio"),
    ("destaques", 15, "3+ destaques organizados"),
    ("foto", 10, "Foto de perfil reconhecível"),
    ("fixados", 10, "3 posts fixados fortes"),
    ("consistencia", 10, "Posta 4+ vezes por semana"),
]
PERFIL_EXEMPLO = {"nome": "Perfil Dark", "bio": "Motivação e treino", "link": "", "destaques": [], "foto": True,
                  "fixados": 0, "posts_semana": 3}


def ig_profile(entrada: str | None = None) -> dict:
    p = json.loads(Path(entrada).read_text(encoding="utf-8")) if entrada else PERFIL_EXEMPLO
    bio = p.get("bio", "")
    ok = {
        "nome_com_palavra_chave": bool(re.search(r"(?i)(fit|treino|saude|saúde|motiva|receita|disciplina)", p.get("nome", ""))),
        "bio_promessa": n_palavras(bio) >= 8 and bool(re.search(r"(?i)(ajudo|te mostro|aprenda|sem|em \d+)", bio)),
        "bio_cta": bool(re.search(r"(?i)(👇|clique|baixe|comente|manda|link)", bio)),
        "link": bool(p.get("link")),
        "destaques": len(p.get("destaques", [])) >= 3,
        "foto": bool(p.get("foto")),
        "fixados": p.get("fixados", 0) >= 3,
        "consistencia": p.get("posts_semana", 0) >= 4,
    }
    nota = sum(pts for k, pts, _ in CRITERIOS_PERFIL if ok[k])
    falhas = [d for k, _, d in CRITERIOS_PERFIL if not ok[k]]
    bios = [
        "Disciplina, treino e comida de verdade.\nTe mostro como mudar o corpo em 30 dias sem enrolação.\n👇 Receba o plano grátis",
        "Motivação que vira rotina.\nTreinos curtos + receitas fit para quem não tem tempo.\n👇 Comece hoje (link)",
    ]
    destaques = ["Treino", "Receitas", "Mentalidade", "Resultados", "Comece aqui"]
    return {"agente": "ig-profile", "nota": nota, "criterios_ok": ok, "melhorias": falhas,
            "bios_sugeridas": bios, "destaques_sugeridos": destaques,
            "aviso": "Perfil lido de arquivo JSON (nome, bio, link, destaques, foto, fixados, posts_semana)."}

# --------------------------------------------------------------------------- 7. /ig-plan

DIAS = [("Segunda", "Reel", "Motivação", "12h"), ("Terça", "Carrossel", "Fitness", "19h"),
        ("Quarta", "Reel", "Culinária saudável", "12h"), ("Quinta", "Reel", "Fitness", "18h"),
        ("Sexta", "Carrossel", "Motivação", "12h"), ("Sábado", "Reel", "Culinária saudável", "10h"),
        ("Domingo", "Stories + enquete", "Planejamento da semana", "20h")]
TIPOS_CONTAS = [
    "Perfis de treino em casa com 10k a 100k seguidores", "Nutricionistas de emagrecimento",
    "Páginas de motivação dark/estoicismo", "Receitas fit e marmitas", "Personal trainers de hipertrofia",
    "Perfis de calistenia", "Criadores de rotina matinal", "Páginas de mentalidade e disciplina",
    "Academias locais da sua cidade", "Criadores de receitas high protein",
]


def ig_plan(semana: str | None = None) -> dict:
    roteiros = carregar_roteiros()
    cal = []
    for i, (dia, fmt, tema, hora) in enumerate(DIAS):
        r = roteiros[i % len(roteiros)] if roteiros and fmt == "Reel" else None
        cal.append({"dia": dia, "formato": fmt, "tema": tema, "horario": hora,
                    "peca": r["titulo_interno"] if r else "a definir", "roteiro_id": r["id"] if r else None})
    return {"agente": "ig-plan", "calendario": cal,
            "contas_para_interagir": [{"n": i + 1, "perfil_tipo": t, "como": "Comente 3 posts/dia com valor, sem spam."}
                                      for i, t in enumerate(TIPOS_CONTAS)],
            "aviso": "Sem acesso ao Instagram: listamos 10 TIPOS de contas para buscar; adicione os @ reais em contas.json."}

# --------------------------------------------------------------------------- 8. /ig-human

VICIOS = [(r"—|–", ", ", "travessão"), (r"(?i)\bnão é apenas\b.*?\bmas\b", "", "estrutura 'não é só X, mas Y'"),
          (r"(?i)\bmergulhe\b", "entre", "mergulhe"), (r"(?i)\bem um mundo\b", "num mundo", "'em um mundo'"),
          (r"(?i)\bjornada\b", "caminho", "jornada"), (r"(?i)\bdesbloqueie\b", "descubra", "desbloqueie"),
          (r"(?i)\bem resumo\b,?", "", "'em resumo'"), (r"(?i)\bvale ressaltar\b,?", "", "'vale ressaltar'"),
          (r"(?i)\bpotencialize\b", "melhore", "potencialize"), (r"(?i)\bno entanto\b", "mas", "'no entanto'")]


def ig_human(texto: str) -> dict:
    achados, novo = [], texto
    for padrao, subst, nome in VICIOS:
        n = len(re.findall(padrao, novo))
        if n:
            achados.append(f"{nome} x{n}")
            novo = re.sub(padrao, subst, novo)
    novo = re.sub(r"\s{2,}", " ", novo).replace(" ,", ",").strip()
    fs = frases(novo)
    tamanhos = [n_palavras(f) for f in fs] or [0]
    variacao = statistics.pstdev(tamanhos) if len(tamanhos) > 1 else 0
    nota = max(0, 100 - 8 * len(achados) - (15 if variacao < 3 else 0) - (10 if novo.count("!") > 3 else 0))
    return {"agente": "ig-human", "texto_original": texto, "texto_humanizado": novo, "vicios_encontrados": achados,
            "nota_naturalidade": nota, "dica": "Varie o tamanho das frases e use fala de gente, não de apresentação."
            if variacao < 3 else "Ritmo de frases variado, bom sinal."}

# --------------------------------------------------------------------------- 9. /ig-comment

COMENTARIOS_TPL = [
    "Isso é verdade. Eu mudei {tema} quando parei de esperar motivação. Salvei aqui.",
    "A parte sobre {tema} me pegou. Qual foi a maior dificuldade pra você no começo?",
    "Poucos falam de {tema} assim. Vou testar essa semana e volto aqui contar.",
    "Faltou só falar que {tema} funciona melhor com constância. Parabéns pelo conteúdo!",
]


def ig_comment(entrada: str | None = None) -> dict:
    """Entrada: JSON/CSV com posts de outros (conta, tema/legenda)."""
    posts = ler_tabela(entrada) if entrada else [{"conta": "@exemplo", "tema": "treino em casa"}]
    saida = []
    for i, p in enumerate(posts):
        tema = p.get("tema") or " ".join((p.get("legenda") or "disciplina").split()[:3])
        saida.append({"conta": p.get("conta"), "comentario": COMENTARIOS_TPL[i % len(COMENTARIOS_TPL)].format(tema=tema)})
    return {"agente": "ig-comment", "fonte": "arquivo_de_entrada" if entrada else "exemplo", "aviso": NOTA_SEM_INSTAGRAM,
            "comentarios": saida, "regra": "Nunca cole link nem peça follow; comente com valor e uma pergunta."}

# --------------------------------------------------------------------------- 10. /ig-reply

CATEGORIAS = [
    ("compra", r"(?i)(quanto custa|pre[cç]o|valor|como compro|onde compro|quero comprar|link|pix)",
     "Oi! Te mando os detalhes no direct agora. 🙌", 1),
    ("duvida", r"(?i)(\?|como |qual |quando |onde |pode |d[uú]vida)",
     "Boa pergunta! Já te respondo por aqui: ", 2),
    ("apoio", r"(?i)(parab[eé]ns|amei|top|show|incr[ií]vel|obrigad|salvei|inspirador|🔥|👏|❤)",
     "Obrigado demais! Isso me motiva a continuar. 🔥", 3),
]


def classificar_comentario(txt: str) -> tuple[str, str, int]:
    for nome, padrao, resp, prio in CATEGORIAS:
        if re.search(padrao, txt):
            return nome, resp, prio
    return "ruido", "", 9


def ig_reply(entrada: str | None = None) -> dict:
    """Entrada: JSON/CSV com comentários (usuario, texto)."""
    coms = ler_tabela(entrada) if entrada else [{"usuario": "@a", "texto": "Quanto custa o plano?"},
                                                {"usuario": "@b", "texto": "Parabéns pelo conteúdo!"}]
    out = []
    for c in coms:
        cat, resp, prio = classificar_comentario(str(c.get("texto", "")))
        out.append({"usuario": c.get("usuario"), "texto": c.get("texto"), "categoria": cat, "prioridade": prio, "resposta": resp})
    out.sort(key=lambda x: x["prioridade"])
    return {"agente": "ig-reply", "fonte": "arquivo_de_entrada" if entrada else "exemplo", "aviso": NOTA_SEM_INSTAGRAM,
            "resumo": dict(Counter(o["categoria"] for o in out)), "respostas": out}

# --------------------------------------------------------------------------- 11. /ig-dm


def ig_dm(id_: str | None = None, palavra_chave: str = "DISCIPLINA") -> dict:
    r = obter_roteiro(id_)
    fluxo = [
        {"etapa": "entrega_palavra_chave", "gatilho": f"Comentou/enviou '{palavra_chave}'",
         "mensagem": f"Fala! Aqui está o material de '{r['titulo_interno']}' que você pediu: [LINK]. Me diz depois o que achou. 💪"},
        {"etapa": "abordagem_inicial", "mensagem": "Vi que você curte conteúdo sobre disciplina e treino. Qual seu objetivo hoje: emagrecer, ganhar massa ou criar constância?"},
        {"etapa": "convite_parceria", "mensagem": "Tenho trabalhado com poucos perfis do nicho em parcerias de conteúdo. Se fizer sentido pra você, posso te passar como funciona. Topa conversar?"},
        {"etapa": "follow_up_1", "espera_horas": 24, "mensagem": "Passando só pra saber se o material te ajudou. Qualquer dúvida, é só falar."},
        {"etapa": "follow_up_2", "espera_horas": 72, "mensagem": "Última por aqui: se quiser o próximo plano, é só responder 'quero'. Sem pressa."},
    ]
    prompts = [prompt_dark("Phone screen showing a direct message conversation in a dark room, glowing screen, moody.")]
    return pacote(r["titulo_interno"], r["gancho_tela"], "\n\n".join(f["mensagem"] for f in fluxo), prompts,
                  f"Comente '{palavra_chave}' e receba no direct.", agente="ig-dm", fluxo=fluxo,
                  aviso="Mensagens para envio manual ou ferramenta de automação; sem integração com o Direct.")

# --------------------------------------------------------------------------- 12. /ig-repurpose


def ig_repurpose(entrada: str | None = None, texto: str | None = None) -> dict:
    """Quebra conteúdo longo em 7 Reels + 3 carrosséis (1 semana), por blocos de ideias."""
    if entrada:
        texto = Path(entrada).read_text(encoding="utf-8")
    if not texto:
        raise SystemExit("Informe --entrada arquivo.txt ou --texto '...'")
    paragrafos = [p.strip() for p in re.split(r"\n\s*\n", texto) if n_palavras(p) >= 12]
    if len(paragrafos) < 10:
        fs = frases(texto)
        paragrafos = [" ".join(fs[i:i + 3]) for i in range(0, len(fs), 3)]
    paragrafos = [p for p in paragrafos if p]
    n_reels = min(7, len(paragrafos))
    reels = []
    for i, p in enumerate(paragrafos[:n_reels]):
        fs = frases(p)
        reels.append({"dia": DIAS[i][0], "formato": "Reel", "gancho_sugerido": fs[0][:80],
                      "roteiro_base": p, "duracao_estimada_s": round(n_palavras(p) / PALAVRAS_POR_SEGUNDO)})
    resto = paragrafos[n_reels:] or paragrafos[:3]
    tam = max(1, -(-len(resto) // 3))
    carrosseis = [{"titulo": frases(g[0])[0][:60], "laminas": [frases(x)[0] for x in g][:8]}
                  for g in (resto[i:i + tam] for i in range(0, len(resto), tam))][:3]
    return {"agente": "ig-repurpose", "palavras_origem": n_palavras(texto), "reels": reels, "carrosseis": carrosseis,
            "claude_preenche": ["Reescrever cada roteiro_base no formato padrão (gancho, narração, prompts em inglês, legenda)."]}

# --------------------------------------------------------------------------- 13. /ig-audit


def ig_audit(entrada: str | None = None) -> dict:
    """Ranking por alcance real e compartilhamento/salvamento, não só views."""
    posts = ler_tabela(entrada) if entrada else []
    if not posts:
        raise SystemExit("ig-audit exige --entrada posts.json|csv (campos: id, alcance, views, compartilhamentos, salvos, comentarios, likes)")
    for p in posts:
        alc = p.get("alcance") or p.get("views") or 1
        sh, sv = p.get("compartilhamentos", p.get("shares", 0)), p.get("salvos", p.get("saves", 0))
        p["_taxa_compart"] = round(100 * sh / alc, 2)
        p["_score"] = round(100 * (3 * sh + 2 * sv + p.get("comentarios", 0) + 0.2 * p.get("likes", 0)) / alc, 2)
    rank = sorted(posts, key=lambda p: -p["_score"])
    corte = max(1, len(rank) // 3)
    return {"agente": "ig-audit", "fonte": "arquivo_de_entrada", "aviso": NOTA_SEM_INSTAGRAM,
            "ranking": [{"pos": i + 1, "id": p.get("id"), "score": p["_score"], "compart_pct": p["_taxa_compart"]}
                        for i, p in enumerate(rank)],
            "repetir": [p.get("id") for p in rank[:corte]], "parar": [p.get("id") for p in rank[-corte:]],
            "relatorio": f"Repita o formato dos {corte} melhores (maior compartilhamento/salvos por alcance); pare os {corte} piores."}

# --------------------------------------------------------------------------- /ig-reel + VOZ (ElevenLabs)

import logging
import time
from datetime import datetime

log = logging.getLogger("sistema_agentes")
MIDIA_DIR = BASE_DIR / "midia_gerada"
AUDIO_DIR = MIDIA_DIR / "audio"
ROTEIROS_GERADOS_DIR = MIDIA_DIR / "roteiros"
USO_FILE = MIDIA_DIR / "uso_elevenlabs.json"
LIMITE_MENSAL_CHARS = 10_000   # plano gratuito ElevenLabs
MARGEM_SEGURANCA = 500
LIMITE_NARRACAO = 800
VOICE_ID_PADRAO = "pNInz6obpgDQGcFmaJgB"
ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
ANTHROPIC_MODEL = "claude-sonnet-5-5"


class LimiteExcedido(Exception):
    pass


def _carregar_env() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv(BASE_DIR / ".env")
    except ImportError:
        pass


def _nicho_do_tema(tema: str) -> str:
    t = tema.lower()
    if re.search(r"receita|comida|marmita|dieta|prote[ií]na|caf[eé]|refei", t):
        return "culinaria"
    if re.search(r"treino|muscul|academia|corpo|emagre|hipertrofia|cardio", t):
        return "fitness"
    return "motivacao"


CENAS_POR_NICHO = {
    "motivacao": ["Extreme close-up of an alarm clock in a dark bedroom, cold blue light, slow-motion hand turning it off.",
                  "Silhouette of a man tying sneakers at dawn, rim light, moody.",
                  "Slow-motion wide shot of him running on an empty foggy street, streetlights glowing.",
                  "Close-up of sweat dripping onto concrete, dramatic backlight."],
    "fitness": ["Extreme close-up of chalked hands gripping a barbell in a dim gym, single overhead light.",
                "Slow-motion heavy deadlift, dust floating in a shaft of light, high contrast.",
                "Silhouette of an athlete doing pull-ups against a dark window, rim light.",
                "Close-up of a face breathing hard, sweat dripping, moody shadows."],
    "culinaria": ["Top-down shot of grilled chicken and vegetables on a black slate board, steam rising, low key light.",
                  "Slow-motion close-up of olive oil drizzling over a salad, dark background, single spotlight.",
                  "Hands slicing an avocado on a dark wooden table, moody side lighting.",
                  "Meal prep containers lined up on a dark counter, cinematic shallow depth of field."],
}


def gerar_roteiro_template(tema: str) -> dict:
    """Roteiro por template (padrão, sem custo). Estrutura: gancho, quebra de padrão, lição, CTA."""
    tema = tema.strip().rstrip(".!?")
    nicho = _nicho_do_tema(tema)
    gancho = f"Ninguém te conta isso sobre {tema}."
    narr = (f"{gancho} Todo mundo repete o mesmo erro e espera um resultado diferente. "
            f"Mas {tema} não é sobre motivação, é sobre repetição. "
            "Pare de esperar o momento perfeito. Comece pequeno, comece hoje, e faça de novo amanhã. "
            "O primeiro passo é simples: escolha uma ação mínima e cumpra sem negociar. "
            "Depois aumente um pouco a cada semana. Em trinta dias, você não reconhece o espelho. "
            "Salve esse vídeo e comece agora.")
    cenas = CENAS_POR_NICHO[nicho]
    tags = {"motivacao": ["#motivacao", "#disciplina", "#mentalidade", "#foco", "#reels"],
            "fitness": ["#treino", "#fitness", "#hipertrofia", "#disciplina", "#reels"],
            "culinaria": ["#receitafit", "#comidasaudavel", "#marmita", "#emagrecimento", "#reels"]}[nicho]
    legenda = (f"{gancho}\n\n✅ Escolha uma ação mínima\n✅ Cumpra sem negociar\n✅ Repita por 30 dias\n\n"
               f"💾 Salve para lembrar e comente \"EU VOU\" 👇\n\n" + " ".join(tags))
    return {"id": datetime.now().strftime("%Y%m%d%H%M%S"), "nicho": nicho,
            "titulo_interno": tema[:60].capitalize(), "gancho_tela": " ".join(f"NINGUÉM CONTA ISSO: {tema}".upper().split()[:5]),
            "texto_narracao_elevenlabs": narr[:LIMITE_NARRACAO],
            "prompt_video_ia_en": [prompt_dark(f"Scene {i + 1}: {c}") for i, c in enumerate(cenas)],
            "legenda_instagram": legenda, "hashtags": tags, "status": "pendente", "origem": "template"}


def gerar_roteiro_anthropic(tema: str, api_key: str, session=None) -> dict:
    """OPCIONAL: só usado se ANTHROPIC_API_KEY existir (gera custo). Cai no template em caso de erro."""
    import requests
    session = session or requests
    instr = ("Crie um roteiro de Reels (30 a 45s) em pt-BR, tom motivacional, sobre o tema dado. Responda SOMENTE JSON com as chaves: "
             "titulo_interno, gancho_tela (max 5 palavras), texto_narracao_elevenlabs (max 800 caracteres, sem marcações), "
             "prompt_video_ia_en (lista de 4 cenas EM INGLÊS, cada uma terminando com 'Style: " + ESTILO_DARK + ".'), "
             "legenda_instagram (pt-BR, bullets e hashtags).")
    r = session.post("https://api.anthropic.com/v1/messages", timeout=60,
                     headers={"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                     json={"model": ANTHROPIC_MODEL, "max_tokens": 1500, "system": instr,
                           "messages": [{"role": "user", "content": f"Tema: {tema}"}]})
    if r.status_code != 200:
        raise RuntimeError(f"Anthropic HTTP {r.status_code}: {r.text[:200]}")
    txt = r.json()["content"][0]["text"]
    dados = json.loads(txt[txt.index("{"): txt.rindex("}") + 1])
    base = gerar_roteiro_template(tema)
    base.update({k: dados[k] for k in ("titulo_interno", "gancho_tela", "texto_narracao_elevenlabs",
                                       "prompt_video_ia_en", "legenda_instagram") if k in dados})
    base["origem"] = "anthropic"
    return base


def gerar_roteiro(tema: str, usar_api: bool = True) -> dict:
    key = os.getenv("ANTHROPIC_API_KEY")
    if usar_api and key:
        try:
            return gerar_roteiro_anthropic(tema, key)
        except Exception as e:
            log.warning("API Anthropic falhou (%s); usando template.", e)
    return gerar_roteiro_template(tema)


def _uso_mes() -> dict:
    mes = datetime.now().strftime("%Y-%m")
    try:
        d = json.loads(USO_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"mes": mes, "chars": d.get("chars", 0) if d.get("mes") == mes else 0}


def validar_limite_caracteres(texto: str) -> dict:
    """Contador simples: soma o uso do mês + este texto; levanta LimiteExcedido se passar do limite seguro."""
    uso = _uso_mes()
    novo = uso["chars"] + len(texto)
    teto = LIMITE_MENSAL_CHARS - MARGEM_SEGURANCA
    if len(texto) > LIMITE_NARRACAO:
        raise LimiteExcedido(f"Narração com {len(texto)} caracteres passa de {LIMITE_NARRACAO}.")
    if novo > teto:
        raise LimiteExcedido(f"Uso do mês {uso['chars']} + {len(texto)} = {novo} passa do teto seguro de {teto} "
                             f"(plano grátis {LIMITE_MENSAL_CHARS}).")
    return {"usado": uso["chars"], "este_texto": len(texto), "total_apos": novo, "restante": teto - novo}


def registrar_uso(n: int) -> None:
    uso = _uso_mes()
    MIDIA_DIR.mkdir(parents=True, exist_ok=True)
    USO_FILE.write_text(json.dumps({"mes": uso["mes"], "chars": uso["chars"] + n}), encoding="utf-8")


def sintetizar_voz(texto: str, api_key: str, voice_id: str, session=None, tentativas: int = 3) -> bytes:
    import requests
    session = session or requests
    ultimo = None
    for t in range(1, tentativas + 1):
        try:
            r = session.post(ELEVEN_URL.format(voice_id=voice_id), timeout=60,
                             headers={"xi-api-key": api_key, "Accept": "audio/mpeg", "Content-Type": "application/json"},
                             json={"text": texto, "model_id": "eleven_multilingual_v2",
                                   "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}})
            if r.status_code == 200:
                return r.content
            if r.status_code in (401, 403, 422):
                raise RuntimeError(f"ElevenLabs HTTP {r.status_code}: {r.text[:200]}")
            ultimo = f"HTTP {r.status_code}: {r.text[:200]}"
        except requests.RequestException as e:
            ultimo = f"conexão: {e}"
        log.warning("ElevenLabs tentativa %d/%d falhou: %s", t, tentativas, ultimo)
        time.sleep(2 ** t)
    raise RuntimeError(f"ElevenLabs falhou após {tentativas} tentativas: {ultimo}")


def reel_com_voz(tema: str, usar_api: bool = True, gerar_audio: bool = True, session=None) -> dict:
    """Fluxo completo: tema -> roteiro -> valida limite -> áudio ElevenLabs -> salva mp3 + json."""
    _carregar_env()
    rot = gerar_roteiro(tema, usar_api)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    ROTEIROS_GERADOS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = ROTEIROS_GERADOS_DIR / f"reels_{ts}.json"
    resultado = {"roteiro": rot, "roteiro_json": str(json_path), "audio": None, "erro_audio": None}
    if gerar_audio:
        try:
            resultado["contador"] = validar_limite_caracteres(rot["texto_narracao_elevenlabs"])
            key = os.getenv("ELEVENLABS_API_KEY")
            if not key:
                raise RuntimeError("ELEVENLABS_API_KEY não definida no .env")
            mp3 = sintetizar_voz(rot["texto_narracao_elevenlabs"], key,
                                 os.getenv("ELEVENLABS_VOICE_ID") or VOICE_ID_PADRAO, session)
            AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            (AUDIO_DIR / f"reels_{ts}.mp3").write_bytes(mp3)
            registrar_uso(len(rot["texto_narracao_elevenlabs"]))
            resultado["audio"] = str(AUDIO_DIR / f"reels_{ts}.mp3")
        except (LimiteExcedido, RuntimeError) as e:
            resultado["erro_audio"] = str(e)
    json_path.write_text(json.dumps({**rot, "audio": resultado["audio"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    return resultado


# --------------------------------------------------------------------------- MENU INTERATIVO

MENU = """===================================================
   🤖 AGÊNCIAS DE IA - CONTROLE DE SOCIAL MEDIA 🤖
===================================================
[/ig-viral]     - Analisar Virais       [/ig-plan]   - Calendário Semanal
[/ig-reel]      - Criar Roteiro + ÁUDIO [/ig-human]  - Humanizar Texto
[/ig-caption]   - Criar Legenda         [/ig-comment]- Gerar Comentários
[/ig-carousel]  - Criar Carrossel       [/ig-reply]  - Responder Posts
[/ig-story]     - Planejar Stories      [/ig-dm]     - Fluxo de Direct
[/ig-profile]   - Otimizar Perfil       [/ig-repurpose]- Reaproveitar Post
[/ig-audit]     - Auditoria de Dados
==================================================="""


def _perguntar(msg: str, entrada=input) -> str:
    return entrada(msg).strip()


def menu_interativo(entrada=input, saida=print) -> int:
    saida(MENU)
    while True:
        try:
            cmd = _perguntar("Digite o comando desejado (ou 'sair'): ", entrada)
        except (EOFError, KeyboardInterrupt):
            saida()
            return 0
        if cmd.lower() in ("sair", "exit", "q"):
            return 0
        nome = cmd.lstrip("/").lower()
        if nome not in AGENTES:
            saida(f"Comando inválido: {cmd}")
            continue
        try:
            if nome == "ig-reel":
                tema = _perguntar("Tema do vídeo: ", entrada)
                if not tema:
                    saida("Tema vazio.")
                    continue
                res = reel_com_voz(tema)
                saida(json.dumps(res["roteiro"], ensure_ascii=False, indent=2))
                saida(f"Roteiro salvo: {res['roteiro_json']}")
                saida(f"Áudio: {res['audio']}" if res["audio"] else f"Áudio NÃO gerado: {res['erro_audio']}")
                continue
            id_ = entrada_arq = texto = None
            if nome in ("ig-caption", "ig-carousel", "ig-story", "ig-dm"):
                id_ = _perguntar("Id do roteiro (ex.: 001): ", entrada) or None
            elif nome == "ig-human":
                texto = _perguntar("Cole o texto: ", entrada)
            elif nome in ("ig-viral", "ig-comment", "ig-reply", "ig-profile", "ig-audit", "ig-repurpose"):
                entrada_arq = _perguntar("Arquivo de entrada (JSON/CSV/TXT, vazio = exemplo): ", entrada) or None
            saida(json.dumps(executar(nome, id_, entrada_arq, texto), ensure_ascii=False, indent=2))
        except SystemExit as e:
            saida(f"Erro: {e}")
        except Exception as e:  # o menu não deve cair por erro de um agente
            saida(f"Erro inesperado: {e}")


# --------------------------------------------------------------------------- CLI

AGENTES = {
    "ig-viral": ("Viralização", ig_viral), "ig-reel": ("Roteiro de Reels", ig_reel),
    "ig-caption": ("Legendas", ig_caption), "ig-carousel": ("Carrossel", ig_carousel),
    "ig-story": ("Stories", ig_story), "ig-profile": ("Otimizador de Perfil", ig_profile),
    "ig-plan": ("Planejador", ig_plan), "ig-human": ("Humanizador", ig_human),
    "ig-comment": ("Comentários", ig_comment), "ig-reply": ("Respostas", ig_reply),
    "ig-dm": ("Direct", ig_dm), "ig-repurpose": ("Reaproveitador", ig_repurpose), "ig-audit": ("Auditoria", ig_audit),
}


def executar(comando: str, id_: str | None = None, entrada: str | None = None, texto: str | None = None) -> dict:
    cmd = comando.lstrip("/").lower()
    if cmd not in AGENTES:
        raise SystemExit(f"Comando desconhecido: {comando}. Use --lista.")
    f = AGENTES[cmd][1]
    if cmd in ("ig-reel", "ig-caption", "ig-carousel", "ig-story", "ig-dm"):
        return f(id_)
    if cmd == "ig-human":
        t = texto or (Path(entrada).read_text(encoding="utf-8") if entrada else None)
        if not t:
            raise SystemExit("ig-human exige --texto ou --entrada")
        return f(t)
    if cmd == "ig-repurpose":
        return f(entrada, texto)
    if cmd == "ig-plan":
        return f()
    return f(entrada)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comando", nargs="?", help="ex.: ig-reel ou /ig-reel")
    ap.add_argument("id", nargs="?", help="id do roteiro (ex.: 001)")
    ap.add_argument("--entrada", help="arquivo JSON/CSV/TXT de entrada")
    ap.add_argument("--texto", help="texto direto (ig-human, ig-repurpose)")
    ap.add_argument("--saida", help="salva o resultado em JSON")
    ap.add_argument("--lista", action="store_true", help="lista os 13 atalhos")
    ap.add_argument("--tema", help="ig-reel: gera roteiro novo + áudio ElevenLabs")
    ap.add_argument("--sem-audio", action="store_true", help="ig-reel --tema: não chama a ElevenLabs")
    ap.add_argument("--sem-api", action="store_true", help="ig-reel --tema: ignora ANTHROPIC_API_KEY")
    a = ap.parse_args(argv)
    if not a.comando and not a.lista:
        return menu_interativo()
    if a.tema and a.comando and a.comando.lstrip("/") == "ig-reel":
        res = reel_com_voz(a.tema, usar_api=not a.sem_api, gerar_audio=not a.sem_audio)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 1 if res["erro_audio"] else 0
    if a.lista or not a.comando:
        for k, (nome, _) in AGENTES.items():
            print(f"/{k:<14} {nome}")
        return 0
    res = executar(a.comando, a.id, a.entrada, a.texto)
    out = json.dumps(res, ensure_ascii=False, indent=2)
    if a.saida:
        Path(a.saida).write_text(out, encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
