import pytest

from labkit import MissingSecret, load_env, redact, require_secret


def test_load_env_reads_keys_and_skips_noise(tmp_path, monkeypatch):
    monkeypatch.delenv("LAB_A", raising=False)
    monkeypatch.delenv("LAB_B", raising=False)
    env = tmp_path / ".env"
    env.write_text('# comment\n\nLAB_A=one\nexport LAB_B="two words"\nnonsense\n')

    assert load_env(env) == {"LAB_A": "one", "LAB_B": "two words"}
    assert require_secret("LAB_B") == "two words"


def test_real_environment_wins_over_env_file(tmp_path, monkeypatch):
    monkeypatch.setenv("LAB_A", "from-shell")
    env = tmp_path / ".env"
    env.write_text("LAB_A=from-file\n")
    load_env(env)
    assert require_secret("LAB_A") == "from-shell"


def test_missing_file_is_fine(tmp_path):
    assert load_env(tmp_path / "nope.env") == {}


def test_missing_secret_names_the_key_not_a_value(monkeypatch):
    monkeypatch.setenv("LAB_EMPTY", "   ")
    with pytest.raises(MissingSecret, match="LAB_EMPTY is not set"):
        require_secret("LAB_EMPTY")


@pytest.mark.parametrize("value, expected", [
    ("sk-ant-abc123xyz0", "sk-a…(17 chars)"),
    ("short", "…(5 chars)"),
    ("", "(0 chars)"),
])
def test_redact(value, expected):
    assert redact(value) == expected
