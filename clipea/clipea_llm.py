"""LLM
Interactions with `llm` python library
"""
import os
import llm.cli
import llm
import clipea.cli
from clipea import ENV, HOME_PATH, CLIPEA_DIR, utils


def init_llm(llm_model: str = "") -> llm.Model:
    """Initialize base llm library with user's `llm_model`

    Args:
        llm_model (str, optional): LLM model name (ex: "gpt-4").
                                   Defaults to content of {clipea config}/clipea_default_model.txt.

    Returns:
        llm.Model
    """
    clipea_default_model_path = utils.get_config_file_with_fallback(
        home=HOME_PATH,
        fallback=CLIPEA_DIR,
        appname="clipea",
        filename="clipea_default_model.txt",
    )
    model = llm.get_model(
        llm_model or llm.cli.get_default_model(filename=clipea_default_model_path)
    )

    if model.needs_key:
        model.key = llm.get_key("", model.needs_key, model.key_env_var)
    return model


def stream_commands(response: llm.Response, command_prefix: str = "") -> None:
    """Streams llm response which returns shell commands
    If a valid shell commands is returned, either prompt to execute it or
    put it in zsh's command buffer
    The processing is done internally with a nested function `process_command`
    A command is considered valid if it starts with '$ ' and is a full line of answer

    Args:
        response (llm.Response): LLM's answer to user's prompt
        command_prefix (str, optional): What to write before streaming the commands. Defaults to "".
    """
    output_file = os.getenv("CLIPEA_CMD_OUTPUT_FILE")
    commands = []

    def process_line(line: str) -> None:
        if line.startswith("$ "):
            command = line[2:].rstrip("\r")
            if output_file:
                commands.append(command)
            else:
                clipea.cli.execute_with_prompt(command, shell=ENV["shell"])

    print(command_prefix, end="")
    pending = ""
    for chunk in response:
        print(chunk, end="", flush=True)
        *lines, pending = (pending + chunk).split("\n")
        for line in lines:
            process_line(line)

    if pending.startswith("$ "):
        print()
        process_line(pending)

    if output_file:
        utils.write_to_file(output_file, ";".join(commands) + os.linesep)
