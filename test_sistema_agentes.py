import json
import pytest
import sistema_agentes as sa


def test_treze_atalhos():
    assert len(sa.AGENTES) == 13


@pytest.mark.parametrize("cmd", ["ig-reel", "ig-caption", "ig-carousel", "ig-story", "ig-dm"])
def test_formato_postagem(cmd):
    r = sa.executar("/" + cmd, "001")
    for k in ("titulo_interno", "gancho_tela", "texto_narracao_elevenlabs", "prompt_video_ia_en", "legenda_instagram"):
        assert k in r
    assert all("Dark Aesthetic" in p for p in r["prompt_video_ia_en"])


def test_reel_tres_ganchos_e_cenas():
    r = sa.ig_reel("002")
    assert len(r["ganchos"]) == 3 and r["cenas"] and r["avisos_queda"]


def test_caption_125():
    r = sa.ig_caption("001")
    assert r["tamanho_antes_do_mais"] <= 125


def test_carousel_formato():
    r = sa.ig_carousel("001")
    assert r["formato"] == "1080x1350" and r["laminas"][0]["papel"].startswith("Capa")


def test_profile_nota():
    assert 0 <= sa.ig_profile()["nota"] <= 100


def test_plan():
    r = sa.ig_plan()
    assert len(r["calendario"]) == 7 and len(r["contas_para_interagir"]) == 10


def test_human_remove_travessao():
    r = sa.ig_human("Treine — sempre. Mergulhe nessa jornada — hoje.")
    assert "—" not in r["texto_humanizado"] and r["nota_naturalidade"] < 100


def test_reply_prioriza_compra():
    r = sa.ig_reply()
    assert r["respostas"][0]["categoria"] == "compra"


def test_audit_e_viral(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps([
        {"id": "a", "alcance": 1000, "views": 1000, "compartilhamentos": 50, "salvos": 40, "legenda": "Em 30 dias você muda"},
        {"id": "b", "alcance": 1000, "views": 900, "compartilhamentos": 1, "salvos": 0},
        {"id": "c", "alcance": 1000, "views": 5000, "compartilhamentos": 2, "salvos": 1, "legenda": "Pare de dormir tarde?"},
    ]))
    au = sa.ig_audit(str(f))
    assert au["repetir"] == ["a"] and au["parar"] == ["b"]
    assert sa.ig_viral(str(f))["virais"] == 1


def test_repurpose_dm_comment():
    t = " ".join(f"Esta é a frase número {i} com palavras suficientes para contar." for i in range(40))
    r = sa.ig_repurpose(texto=t)
    assert len(r["reels"]) == 7 and r["carrosseis"]
    assert len(sa.ig_dm("001")["fluxo"]) == 5
    assert sa.ig_comment()["comentarios"]


class _Resp:
    def __init__(self, code, content=b"MP3"):
        self.status_code, self.content, self.text = code, content, "x"


class _Sess:
    def __init__(self, code=200):
        self.code = code

    def post(self, *a, **k):
        return _Resp(self.code)


@pytest.fixture
def midia(tmp_path, monkeypatch):
    monkeypatch.setattr(sa, "MIDIA_DIR", tmp_path)
    monkeypatch.setattr(sa, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(sa, "ROTEIROS_GERADOS_DIR", tmp_path / "roteiros")
    monkeypatch.setattr(sa, "USO_FILE", tmp_path / "uso.json")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return tmp_path


def test_template_roteiro():
    r = sa.gerar_roteiro_template("treino de perna")
    assert len(r["texto_narracao_elevenlabs"]) <= 800 and "Dark Aesthetic" in r["prompt_video_ia_en"][0]


def test_reel_com_voz_salva_arquivos(midia):
    res = sa.reel_com_voz("disciplina", session=_Sess())
    assert res["audio"] and (midia / "audio").glob("reels_*.mp3")
    assert list((midia / "roteiros").glob("reels_*.json"))
    assert sa._uso_mes()["chars"] > 0


def test_limite_bloqueia(midia):
    sa.registrar_uso(9_800)
    res = sa.reel_com_voz("disciplina", session=_Sess())
    assert res["audio"] is None and "teto" in res["erro_audio"]


def test_erro_api_nao_derruba(midia, monkeypatch):
    monkeypatch.setattr(sa.time, "sleep", lambda s: None)
    res = sa.reel_com_voz("x", session=_Sess(500))
    assert res["audio"] is None and "falhou" in res["erro_audio"]


def test_menu(midia, monkeypatch, capsys):
    monkeypatch.setattr(sa, "sintetizar_voz", lambda *a, **k: b"MP3")
    resp = iter(["/ig-reel", "foco", "/ig-plan", "xyz", "sair"])
    saida = []
    assert sa.menu_interativo(lambda m: next(resp), saida.append) == 0
    assert "Comando inválido" in "\n".join(saida) and "ig-viral" in saida[0]
