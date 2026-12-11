"""Inspect authored sync fields, including dictionaries inside Python shot definitions."""
import ast
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/direct-mental-world-motion/scripts"))
from word_clock import typed_times


class TimingRules(unittest.TestCase):
    def test_reject_seconds(self):
        for row in ({"word_sync":{"at":.3}}, {"ends_on":"3.52s"}, {"cue_seconds":2}):
            self.assertTrue(typed_times(row))
        self.assertFalse(typed_times({"word_sync":{"lands_on":"due#3"}, "start_seconds":1}))

    def test_shot_definitions(self):
        issues = []
        for root in (ROOT/"examples", ROOT/"shots", ROOT/"skills/direct-mental-world-motion/scripts/compositor/examples"):
            for path in root.rglob("*"):
                if path.suffix not in {".json",".py"} or "acceptance" in path.parts:
                    continue
                text = path.read_text(encoding="utf8")
                if not any(token in text for token in ("sync","cue_seconds","lands_on","ends_on","reveal_seconds","lands_at_seconds","ends_at_seconds")):
                    continue
                if path.suffix == ".json":
                    issues.extend((str(path), key) for key in typed_times(json.loads(text)))
                else:
                    for node in ast.walk(ast.parse(text)):
                        if isinstance(node, ast.Dict):
                            for key, value in zip(node.keys,node.values):
                                if not isinstance(key,ast.Constant) or not isinstance(key.value,str):
                                    continue
                                try:
                                    selected = ast.literal_eval(value)
                                except (ValueError, TypeError):
                                    continue
                                issues.extend((str(path),node.lineno,k) for k in typed_times({key.value:selected}))
        self.assertFalse(issues, issues[:8])


if __name__ == "__main__":
    unittest.main()
