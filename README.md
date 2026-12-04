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
`ANTHROPIC_API_KEY`, `ELEVENLABS_API_KEY`, `RAILWAY_TOKEN` (veja `.env.example`). Nunca commite o `.env`.
