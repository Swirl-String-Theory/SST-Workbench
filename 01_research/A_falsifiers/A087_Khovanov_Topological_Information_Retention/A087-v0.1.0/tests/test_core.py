import unittest
import numpy as np
from khret.controls import run
from khret.khovanov import braid,compute,Diagram
from khret.projection import analyze_curves
class Core(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=run()
    def test_controls(self):
        self.assertEqual([self.r['gates'][i]['status'] for i in (0,1,3)],['PASS']*3)
    def test_borromean(self):
        self.assertEqual(self.r['cases']['borromean']['rank_total'],32);self.assertEqual(self.r['cases']['unlink3']['rank_total'],8)
    def test_moves(self):self.assertTrue(all(self.r['moves'].values()))
    def test_mirror(self):self.assertTrue(self.r['mirror_grading_control'])
    def test_budget(self):
        with self.assertRaises(ValueError):compute(braid(2,[1]*11))
    def test_bad_ports(self):
        with self.assertRaises(ValueError):Diagram((1,),((0,1),(0,3)))
    def test_degenerate_geometry(self):self.assertEqual(analyze_curves([np.zeros((4,3))])['status'],'UNRESOLVED')
    def test_no_physics_promotion(self):self.assertTrue(all(self.r['gates'][i]['status']=='BLOCKED' for i in (2,5,6,7,8)))
if __name__=='__main__':unittest.main()
