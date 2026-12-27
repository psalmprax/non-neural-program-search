"""Cross-repo focused checks; skip if the optional APEDP companion is absent."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
try:
    from omega_ir_joint_gap_study import valid_order,verify_schedule,prove_simultaneous
except ModuleNotFoundError as ex:
    if ex.name!='apedp_dyn':raise
    valid_order=None


def gap(q,a,b,*controls):
    return {'q':q,'gap':[a,b],'after':[1<<w for w in controls]}


@unittest.skipIf(valid_order is None,'APEDP companion not installed')
class JointGapTest(unittest.TestCase):
    def test_dependency_endpoint_order(self):
        a=gap(10,1,7,2);b=gap(11,2,7,10)
        self.assertEqual(valid_order([b,a]),{7:[1,0]})

    def test_conflicts(self):
        self.assertIsNone(valid_order([gap(10,1,7,2),gap(10,2,6,3)]))
        self.assertIsNone(valid_order([gap(10,1,7,2),gap(11,2,6,10)]))
        self.assertIsNone(valid_order([gap(10,1,7,11),gap(11,2,7,10)]))

    def test_source_touch_rejected(self):
        events=[(33,(1,10),None,None),(33,(1,10),None,None)]
        with self.assertRaises(ValueError):verify_schedule(events,[gap(10,0,1,1)])

    def test_joint_branch_and_omitted_phase(self):
        p=prove_simultaneous([gap(10,1,7,2),gap(11,2,7,10)])
        self.assertEqual(p['proof']['opaque'],0)
        self.assertEqual(p['proof']['measurements'],2)
        self.assertIn('mismatch',p['omitted_phase'])
