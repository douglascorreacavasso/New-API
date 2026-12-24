"""Run: PYTHONPATH=../learning python -B -m unittest discover -s ."""
from hashlib import sha256
from copy import deepcopy
import unittest
from learning import EvidenceGraph

class Boundary(unittest.TestCase):
    def setUp(self):
        self.e = dict(id='a'*64, receipt=sha256(b'fixture-verified-by-test').hexdigest(),
                      contract='validate', condition='local', candidate='strict',
                      family='fixture-a', success=False)
    def test_default_verifier_denies(self):
        self.assertFalse(EvidenceGraph().record(self.e))
    def test_bound_verification_rejects_mutated_claim(self):
        e = deepcopy(self.e)
        g = EvidenceGraph(lambda event: event == e)
        self.assertFalse(g.record(dict(e, success=True)))
        self.assertTrue(g.record(e))
        self.assertFalse(g.record(e))
        self.assertIsNone(g.recommend('validate','local',['strict','compat'])['action'])
    def test_rollback_not_replay(self):
        g = EvidenceGraph(lambda event: event==self.e)
        self.assertTrue(g.record(self.e))
        self.assertTrue(g.rollback(0))
        self.assertFalse(g.record(self.e))
        self.assertEqual(g.snapshot()['edges'],[])
