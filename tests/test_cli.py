"""Offline CLI tests using the real llm prompt and response pipeline."""
import sys
from io import StringIO
from unittest.mock import Mock

import llm
import pytest

import clipea
import clipea.clipea_llm
from clipea.__main__ import clipea_main


class EchoModel(llm.Model):
    """Return the prompt in chunks like a streaming provider."""

    model_id = "offline-echo"
    can_stream = True

    def execute(self, prompt, stream, response, conversation):
        assert prompt.system == clipea.SYSTEM_PROMPT
        yield prompt.prompt[:1]
        yield prompt.prompt[1:]


@pytest.fixture(name="offline")
def fixture_offline(monkeypatch, tmp_path):
    """Isolate settings and prevent shell commands from running."""
    monkeypatch.setenv("LLM_USER_PATH", str(tmp_path))
    monkeypatch.setattr(clipea.clipea_llm, "HOME_PATH", str(tmp_path))
    monkeypatch.setattr(llm, "get_model", lambda name: EchoModel())
    monkeypatch.delenv("CLIPEA_CMD_OUTPUT_FILE", raising=False)
    execute = Mock()
    monkeypatch.setattr(clipea.cli, "execute_with_prompt", execute)
    return execute


def test_pipe(offline, monkeypatch, capsys):
    """Piped input accompanies the prompt."""
    monkeypatch.setattr(sys, "argv", ["clipea", "describe", "this"])
    monkeypatch.setattr(sys, "stdin", StringIO("sample\n"))
    clipea_main()
    assert "describe this\n~~~DATA~~~\nsample" in capsys.readouterr().out
    offline.assert_not_called()


def test_buffer(offline, monkeypatch, tmp_path):
    """Preserve commands across chunk boundaries and skip prose."""
    output = tmp_path / "commands"
    monkeypatch.setenv("CLIPEA_CMD_OUTPUT_FILE", str(output))
    monkeypatch.setattr(sys, "argv", ["clipea", "$ pwd\nExplanation\n$ date\n$ ls"])
    monkeypatch.setattr(sys, "stdin", StringIO(""))
    clipea_main()
    assert output.read_text() == "pwd;date;ls\n"
    offline.assert_not_called()


def test_interactive(offline, monkeypatch):
    """Each suggested command needs a separate confirmation."""
    monkeypatch.setattr(sys, "argv", ["clipea", "$ pwd\n$ date"])
    monkeypatch.setattr(sys, "stdin", StringIO(""))
    clipea_main()
    assert [call.args[0] for call in offline.call_args_list] == ["pwd", "date"]
