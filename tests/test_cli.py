from privdicta import cli, engine


def test_self_test_writes_failure_when_model_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "resource_root", lambda: tmp_path)
    out = tmp_path / "result.txt"
    assert cli.main(["--self-test", "parakeet", str(out)]) == 1
    assert out.read_text(encoding="utf-8").startswith("failed parakeet: FileNotFoundError")


def test_self_test_writes_ok(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "self_test", lambda arch: f"ok {arch} dummy ''")
    out = tmp_path / "result.txt"
    assert cli.main(["--self-test", "base", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == "ok base dummy ''\n"
