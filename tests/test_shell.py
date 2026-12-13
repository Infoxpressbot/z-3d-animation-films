"""Offline tests for the shell (no network, no provider calls): python3 tests/test_shell.py"""
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import captions  # noqa: E402
import z3d  # noqa: E402


class Resp(io.BytesIO):
    status = 200
    def __enter__(self): return self
    def __exit__(self, *a): return False


def opener_for(seq):
    calls = []
    def op(req, timeout=0):
        calls.append(json.loads(req.data))
        item = seq.pop(0)
        if isinstance(item, Exception):
            raise item
        code, body = item
        if code != 200:
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(json.dumps(body).encode()))
        return Resp(json.dumps(body).encode())
    op.calls = calls
    return op


CFG = {"INFOXCHANGE_SKILL_KEY": "Z3D-TEST-TEST-TEST-TEST-TEST", "INFOXCHANGE_API_BASE": "http://mock"}


class T(unittest.TestCase):
    def test_retry_same_run_id(self):
        z3d.time.sleep = lambda s: None
        op = opener_for([OSError("net down"), (200, {"ok": True, "charged": True})])
        st, j = z3d.call(CFG, "/v1/run/start", {"run_id": "r-12345678"}, opener=op)
        self.assertTrue(j["ok"]); self.assertEqual([c["run_id"] for c in op.calls], ["r-12345678", "r-12345678"])

    def test_out_of_credits(self):
        op = opener_for([(402, {"ok": False, "error": "insufficient_credits", "message": "You need 50 credits.",
                                "topup_url": "https://infoxchangebot.com/?buy=credits"})])
        st, j = z3d.call(CFG, "/v1/run/start", {"run_id": "r-12345678"}, opener=op)
        self.assertEqual(st, 402); self.assertIn("topup_url", j)

    def test_missing_key(self):
        with self.assertRaises(SystemExit):
            z3d.call({"INFOXCHANGE_API_BASE": "http://mock", "INFOXCHANGE_SKILL_KEY": "paste-your-Z3D-key-here"}, "/v1/key/check", {})

    def test_captions(self):
        words = [["The", 0.0, 0.1], ["power", 0.2, 0.4], ["went", 0.45, 0.6], ["out,", 0.62, 0.9], ["and", 1.0, 1.1]]
        txt, ev = captions.build(words)
        self.assertEqual([e[2] for e in ev], ["The power went", "out", "and"])
        self.assertIn("Dialogue:", txt)


if __name__ == "__main__":
    unittest.main(verbosity=1)
