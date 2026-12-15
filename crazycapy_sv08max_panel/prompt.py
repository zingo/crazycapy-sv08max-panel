"""Moonraker prompt action collection."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class PromptButton:
    label: str
    command: str
    style: str = ""


@dataclass
class Prompt:
    title: str = ""
    text: List[str] = field(default_factory=list)
    buttons: List[PromptButton] = field(default_factory=list)
    visible: bool = False
    revision: int = 0

    def begin(self, title: str) -> None:
        self.title = title
        self.text.clear()
        self.buttons.clear()
        self.visible = False
        self.revision += 1

    def add_text(self, text: str) -> None:
        if text:
            self.text.append(text)
        self.revision += 1

    def add_button(self, label: str, command: str, style: str) -> None:
        self.buttons.append(PromptButton(label, command, style))
        self.revision += 1

    def show(self) -> None:
        self.visible = True
        self.revision += 1

    def end(self) -> None:
        self.visible = False
        self.revision += 1


def apply_prompt_line(prompt: Prompt, message: str) -> bool:
    line = message.strip()
    if line.startswith("//"):
        line = line[2:].strip()
    if not line.startswith("action:prompt_"):
        return False

    action, _, value = line[len("action:") :].partition(" ")
    value = value.strip()
    if action == "prompt_begin":
        prompt.begin(value)
    elif action == "prompt_text":
        prompt.add_text(value)
    elif action in ("prompt_button", "prompt_footer_button"):
        label, _, rest = value.partition("|")
        command, _, style = rest.partition("|")
        prompt.add_button(label, command, style)
    elif action in ("prompt_button_group_start", "prompt_button_group_end"):
        pass
    elif action == "prompt_show":
        prompt.show()
    elif action == "prompt_end":
        prompt.end()
    else:
        return False
    return True
