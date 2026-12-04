# agentes-dark-instagram

Esteira de agentes de IA (roteiro, prompts de vídeo e legenda) para um perfil Dark de Reels (Motivação, Fitness e Culinária Saudável). Será deployada na **Railway**.

## Setup local
```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # preencha as chaves
```

## Railway CLI
Não existe via pip. Instale com npm:
```bash
npm i -g @railway/cli
```
ou pelo script oficial (veja docs.railway.com/guides/cli). Depois: `railway login` e `railway link`.

## Variáveis
`ELEVENLABS_API_KEY`, `RAILWAY_TOKEN` (veja `.env.example`). Nunca commite o `.env`.

## Roteiros (sem API paga)
Os roteiros **não são gerados por API**. Ficam em `roteiros/*.json` (escritos pelo Claude no projeto) e a esteira só lê esses arquivos. Campos: `id`, `nicho`, `titulo_interno`, `gancho_tela`, `texto_narracao_elevenlabs` (≤ 800 caracteres, para caber no plano grátis da ElevenLabs), `prompt_video_ia_en`, `legenda_instagram`, `hashtags`, `status`.
Para novos lotes, peça no projeto e novos arquivos entram nesta pasta.

## Sistema de 13 agentes (`sistema_agentes.py`)
Sem LLM pago. `python sistema_agentes.py --lista` mostra os atalhos; ex.: `python sistema_agentes.py ig-reel 001`.
`ig-viral`, `ig-comment`, `ig-reply` e `ig-audit` não acessam o Instagram: usam `--entrada arquivo.json|csv`. Testes: `pytest`.
