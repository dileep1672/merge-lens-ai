import json
import unittest
from pathlib import Path
from unittest.mock import patch

from merge_lens import core as lens

SAMPLE = Path(__file__).with_name("example.txt").read_text()
BLOCK = "<<<<<<< HEAD\na\n=======\nb\n>>>>>>> other\n"


class LensTests(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(lens.resolve("ok"), "ok")

    def test_multiple(self):
        same = BLOCK.replace("b\n", "a\n")
        self.assertEqual(lens.resolve(same + "middle\n" + same), "a\nmiddle\na\n")

    def test_ancestor(self):
        for base in ("a", "b"):
            text = BLOCK.replace("=======", f"||||||| base\n{base}\n=======")
            self.assertEqual(lens.resolve(text), "b\n" if base == "a" else "a\n")

    def test_no_guess(self):
        with self.assertRaises(ValueError):
            lens.resolve(SAMPLE)

    def test_invalid(self):
        for text in (BLOCK[:15], BLOCK + "=======\n", "<<<<<<< x\n" + BLOCK):
            with self.assertRaises(ValueError):
                lens.resolve(text)

    def test_bad_predictions(self):
        for answer in (None, [], ["\x1b"], ["<<<<<<< x"], ["a\nb"], "text", [1]):
            with self.assertRaises(ValueError):
                lens.resolve(BLOCK, "mock", lambda *_, value=answer: value)

    def test_windows(self):
        text = BLOCK.replace("\n", "\r\n")
        self.assertEqual(lens.resolve(text, "mock", lambda *_: ["ok"]), "ok\r\n")

    @patch("merge_lens.core.http.client.HTTPConnection")
    def test_ollama_contract(self, client):
        response = client.return_value.getresponse.return_value
        response.status = 200
        merged = "    return get(url, timeout=10, retries=3)"
        response.read.return_value = json.dumps(
            {"done": True, "response": json.dumps({"lines": [merged]})}
        ).encode()
        self.assertEqual(
            lens.resolve(SAMPLE, "mock"), "def fetch(url):\n" + merged + "\n"
        )
        method, path, body, _headers = client.return_value.request.call_args.args
        self.assertEqual((method, path), ("POST", "/api/generate"))
        self.assertIn("timeout=5", json.loads(json.loads(body)["prompt"])["base"][0])
