import unittest

from crazycapy_sv08max_panel.prompt import Prompt, apply_prompt_line


class PromptTests(unittest.TestCase):
    def test_temperature_prompt(self):
        prompt = Prompt()
        for line in (
            "// action:prompt_begin TEMPERATURE SELECTION",
            "// action:prompt_text Choose a temperature",
            "// action:prompt_button PLA|_LOW|primary",
            "// action:prompt_footer_button "
            "Cancel|RESPOND TYPE=command MSG=action:prompt_end|error",
            "// action:prompt_show",
        ):
            self.assertTrue(apply_prompt_line(prompt, line))
        self.assertTrue(prompt.visible)
        self.assertEqual(prompt.title, "TEMPERATURE SELECTION")
        self.assertEqual(prompt.text, ["Choose a temperature"])
        self.assertEqual(prompt.buttons[0].label, "PLA")
        self.assertEqual(prompt.buttons[0].command, "_LOW")
        self.assertEqual(prompt.buttons[1].label, "Cancel")
        self.assertTrue(prompt.buttons[1].command.startswith("RESPOND"))

    def test_prompt_groups_are_ignored(self):
        prompt = Prompt()
        self.assertTrue(apply_prompt_line(prompt, "action:prompt_button_group_start"))
        self.assertTrue(apply_prompt_line(prompt, "action:prompt_button_group_end"))
        self.assertEqual(prompt.buttons, [])

    def test_prompt_end(self):
        prompt = Prompt()
        apply_prompt_line(prompt, "action:prompt_begin Test")
        apply_prompt_line(prompt, "action:prompt_show")
        apply_prompt_line(prompt, "action:prompt_end")
        self.assertFalse(prompt.visible)


if __name__ == "__main__":
    unittest.main()
