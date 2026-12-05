from hello_workspace import cli


def test_reports_a_missing_key(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)                 # no .env here
    monkeypatch.delenv(cli.KEY_NAME, raising=False)
    assert cli.main() == 1
    assert "is not set" in capsys.readouterr().out


def test_never_prints_the_whole_key(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(cli.KEY_NAME, "sk-ant-THIS-MUST-NOT-APPEAR")
    assert cli.main() == 0
    assert "THIS-MUST-NOT-APPEAR" not in capsys.readouterr().out
