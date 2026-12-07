from copytrading import github_privado as gp


def test_public_urls_without_token():
    r = gp.file_request("data/vigilar.json", tok="")
    assert r.full_url.startswith("https://raw.githubusercontent.com/") and not r.unredirected_hdrs
    assert gp.zip_request(tok="").full_url.endswith(".zip")


def test_private_urls_with_token():
    r = gp.file_request("data/vigilar.json", tok="abc")
    assert r.full_url.startswith("https://api.github.com/repos/") and "ref=" in r.full_url
    assert r.unredirected_hdrs["Authorization"] == "Bearer abc"      # no viaja a otro servidor al redirigir
    assert r.get_header("Accept") == "application/vnd.github.raw"
    z = gp.zip_request(tok="abc")
    assert "/zipball/" in z.full_url and z.unredirected_hdrs["Authorization"] == "Bearer abc"


def test_token_from_env_or_file(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    f = tmp_path / "t.txt"
    monkeypatch.setattr(gp, "TOKEN_FILES", (f,))
    assert gp.token() is None
    f.write_text(" xyz \n", encoding="utf-8")
    assert gp.token() == "xyz"
    monkeypatch.setenv("GITHUB_TOKEN", "env")
    assert gp.token() == "env"
