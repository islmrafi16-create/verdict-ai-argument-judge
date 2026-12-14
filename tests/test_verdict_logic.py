"""Unit tests for the contract's deterministic logic.

The nondeterministic LLM judging runs on GenLayer validators; what can and
must be tested locally is everything around it: score clamping, winner
derivation, and input validation. The `genlayer` module only exists inside
GenVM, so a minimal stub is injected before importing the contract.
"""

import importlib.util
import sys
import types
import unittest
from pathlib import Path


def load_contract_module():
    genlayer = types.ModuleType("genlayer")
    genlayer.__all__ = ["gl", "TreeMap", "u256", "Address", "allow_storage"]

    class Contract:
        pass

    class Public:
        @staticmethod
        def write(fn):
            return fn

        @staticmethod
        def view(fn):
            return fn

    gl = types.SimpleNamespace(
        Contract=Contract,
        public=Public,
        message=types.SimpleNamespace(
            sender_address=types.SimpleNamespace(as_hex="0x0000000000000000000000000000000000000001")
        ),
        nondet=types.SimpleNamespace(exec_prompt=lambda *a, **k: {}),
    )
    genlayer.TreeMap = dict
    genlayer.u256 = int
    genlayer.Address = str
    genlayer.allow_storage = lambda cls: cls
    genlayer.__path__ = []
    sys.modules["genlayer"] = genlayer
    vm = types.ModuleType("genlayer.gl.vm")
    vm.Return = object
    vm.run_nondet_unsafe = lambda leader, validator: leader()
    gl_pkg = types.ModuleType("genlayer.gl")
    gl_pkg.__path__ = []
    gl_pkg.Contract = gl.Contract
    gl_pkg.public = gl.public
    gl_pkg.message = gl.message
    gl_pkg.nondet = gl.nondet
    gl_pkg.vm = vm
    genlayer.gl = gl_pkg
    sys.modules["genlayer.gl"] = gl_pkg
    sys.modules["genlayer.gl.vm"] = vm

    path = Path(__file__).resolve().parent.parent / "contracts" / "verdict.py"
    spec = importlib.util.spec_from_file_location("verdict", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verdict = load_contract_module()


class NormalizeTests(unittest.TestCase):
    def test_winner_derived_from_totals(self):
        result = verdict._normalize({
            "a": {"clarity": 9, "evidence": 8, "rebuttal": 7},
            "b": {"clarity": 5, "evidence": 5, "rebuttal": 5},
            "reasoning": "A was stronger.",
            "winner": "B",  # model claim must be ignored
        })
        self.assertEqual(result["winner"], "A")
        self.assertEqual(result["a"]["total"], 24)

    def test_scores_clamped(self):
        result = verdict._normalize({
            "a": {"clarity": 99, "evidence": -3, "rebuttal": "x"},
            "b": {"clarity": 1, "evidence": 1, "rebuttal": 1},
        })
        self.assertEqual(result["a"], {"clarity": 10, "evidence": 0,
                                        "rebuttal": 0, "total": 10})

    def test_draw(self):
        side = {"clarity": 5, "evidence": 5, "rebuttal": 5}
        result = verdict._normalize({"a": side, "b": dict(side)})
        self.assertEqual(result["winner"], "draw")

    def test_json_string_reply(self):
        result = verdict._normalize(
            '{"a": {"clarity": 1, "evidence": 1, "rebuttal": 1},'
            ' "b": {"clarity": 2, "evidence": 2, "rebuttal": 2}}'
        )
        self.assertEqual(result["winner"], "B")


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.contract = verdict.Verdict.__new__(verdict.Verdict)
        self.contract.verdicts = {}
        self.contract.count = 0

    def test_short_argument_rejected(self):
        with self.assertRaises(Exception):
            self.contract.judge("Topic?", "too short", "x" * 30)

    def test_long_topic_rejected(self):
        with self.assertRaises(Exception):
            self.contract.judge("t" * 300, "x" * 30, "y" * 30)

    def test_judge_stores_record(self):
        self.contract._judge = lambda topic, a, b: verdict._normalize({
            "a": {"clarity": 8, "evidence": 8, "rebuttal": 8},
            "b": {"clarity": 4, "evidence": 4, "rebuttal": 4},
            "reasoning": "A wins.",
        })
        import json
        record = json.loads(self.contract.judge("Tabs or spaces?",
                                                "a" * 30, "b" * 30))
        self.assertEqual(record["winner"], "A")
        self.assertEqual(record["id"], 1)
        self.assertEqual(self.contract.get_count(), 1)
        self.assertIn('"winner": "A"', self.contract.get_latest())


if __name__ == "__main__":
    unittest.main()
