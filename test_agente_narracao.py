"""Testes sem rede (mock)."""
import pytest
import agente_narracao as a


class Resp:
    def __init__(self, code, content=b"mp3"):
        self.status_code, self.content, self.text = code, content, ""


class FakeSession:
    def __init__(self, codes):
        self.codes, self.calls = list(codes), 0

    def post(self, *args, **kw):
        self.calls += 1
        return Resp(self.codes.pop(0))


def test_narracoes_reais():
    n = a.carregar_narracoes()
    assert len(n) == 10
    assert a.validar_limite([t for _, t in n]) < 10_000


def test_limite_excedido():
    with pytest.raises(a.LimiteExcedido):
        a.validar_limite(["x" * 9600])


def test_gerar_audio_ok_e_retry(monkeypatch):
    monkeypatch.setattr(a.time, "sleep", lambda s: None)
    s = FakeSession([500, 200])
    assert a.gerar_audio("oi", "k", "v", session=s) == b"mp3" and s.calls == 2


def test_gerar_audio_erro_definitivo():
    with pytest.raises(RuntimeError):
        a.gerar_audio("oi", "k", "v", session=FakeSession([401]))


def test_main_salva_sequencial(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "AUDIO_DIR", tmp_path)
    monkeypatch.setattr(a, "gerar_audio", lambda *x, **k: b"mp3")
    monkeypatch.setattr(a, "load_dotenv", lambda: None)
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setattr(a, "BASE_DIR", tmp_path.parent)
    assert a.main([]) == 0
    assert sorted(p.name for p in tmp_path.iterdir())[:2] == ["reels_01.mp3", "reels_02.mp3"]
    assert len(list(tmp_path.iterdir())) == 10
