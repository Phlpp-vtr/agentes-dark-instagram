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
