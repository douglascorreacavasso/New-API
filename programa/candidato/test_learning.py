import unittest
from learning import EvidenceGraph, benchmark, operations
class Tests(unittest.TestCase):
    def test_policy(self):
        e=dict(id='1'*64,receipt='2'*64,contract='format',condition='known',candidate='strict',family='fixture-a',success=True)
        self.assertFalse(EvidenceGraph().record(e))
        g=EvidenceGraph(lambda x:x==e)
        self.assertTrue(g.record(e))
        self.assertFalse(g.record(e))
        self.assertEqual(g.recommend('format','known',['strict','compat'])['status'],'abstain')
        self.assertTrue(g.rollback(0));self.assertFalse(g.record(e))
    def test_holdout(self):
        b=operations()[0]['run']({},None)
        self.assertEqual(b,benchmark())
        self.assertEqual(b['unknown'],'abstain')
        self.assertGreater(b['standard']['successes']['adaptive'],b['standard']['successes']['pooled'])
        self.assertEqual(b['standard']['successes']['adaptive'],b['standard']['successes']['expert'])
        self.assertIsNone(b['action'])
if __name__=='__main__':unittest.main()
