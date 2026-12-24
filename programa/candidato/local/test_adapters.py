import threading
import unittest
from local import adapters
class AllowedReceipts(unittest.TestCase):
    def setUp(self):
        self.ctx = type("Context", (), {"cancel": threading.Event()})()
        self.ops = adapters.operations()
    def payload(self, op):
        return {"fixture": op["schema"]["properties"]["fixture"]["enum"][0]}
    def test_exact_fixed_set(self):
        self.assertEqual({x["id"] for x in self.ops}, {"hip.geometry.bounds", "hip.experience.consult", "motriz.catalog.provenance", "mrcf.native.triage"})
        for op in self.ops:
            self.assertIs(op["mutates"], False)
            self.assertIs(op["schema"]["additionalProperties"], False)
    def test_replay(self):
        for op in self.ops:
            actual = op["run"](self.payload(op), self.ctx)
            self.assertIs(actual["fresh"], False)
            self.assertEqual(actual["operation"], op["id"])
            self.assertEqual(len(actual["source_sha256"]), 64)
    def test_unknown_and_additional_fields(self):
        for op in self.ops:
            for payload in ({}, {"fixture":"other"}, {**self.payload(op), "path":"a"}, {**self.payload(op), "command":"a"}, {**self.payload(op), "url":"a"}):
                with self.assertRaises(ValueError): op["run"](payload, self.ctx)
    def test_cancelled(self):
        self.ctx.cancel.set()
        with self.assertRaisesRegex(ValueError,"cancelled"):
            self.ops[0]["run"](self.payload(self.ops[0]), self.ctx)
    def test_defensive_copy(self):
        op = self.ops[0]
        op["run"](self.payload(op), self.ctx)["observed"]["maximum"][0] = 500
        self.assertEqual(op["run"](self.payload(op), self.ctx)["observed"]["maximum"][0], 5)
if __name__ == "__main__":
    unittest.main()
