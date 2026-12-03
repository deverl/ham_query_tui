"""Clipboard and browser helpers. Both stay out of the search screen."""

from __future__ import annotations

import platform
import shutil
import subprocess


def copy_to_clipboard(text: str) -> None:
    system = platform.system()
    if system == "Darwin":
        _run(["pbcopy"], text)
        return
    if system == "Linux":
        if shutil.which("wl-copy"):
            _run(["wl-copy"], text)
            return
        if shutil.which("xclip"):
            _run(["xclip", "-selection", "clipboard"], text)
            return
    raise OSError("Clipboard is not available on this system.")


def open_url(url: str) -> None:
    system = platform.system()
    if system == "Darwin":
        command = ["open", url]
    elif system == "Windows":
        command = ["cmd", "/c", "start", "", url]
    else:
        command = ["xdg-open", url]
    subprocess.run(command, check=True)


def _run(command: list[str], text: str) -> None:
    subprocess.run(command, input=text, text=True, check=True)
