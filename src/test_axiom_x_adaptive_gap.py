import copy
import unittest
from functools import lru_cache
from itertools import combinations
from unittest.mock import patch, mock_open

from scientia_x.axiom_adaptive_gap import (
    ARMS, Exact, acquire_tree, verify_tree, structural_compile, balanced_compile,
    verify_program, fixed_optimum, precheck, run, audit, digest, Exhausted,
)
from scientia_x.axiom_adaptive_gap_benchmark import FAMILIES, fixture, session, isolated, proc_memory


class AdaptiveGapTests(unittest.TestCase):
    def test_strict_gap_and_negative_control(self):
        for name,n,seed in FAMILIES:
            rows=fixture(name,n,seed)
            b=precheck(rows)
            self.assertEqual(b["fixed_clean"],n-1)
            self.assertEqual(b["fixed_erasure"],2*(n-1))
            self.assertEqual(b["status"],"NO_GAP" if name=="star8" else "STRICT_GAP")
            if name.startswith(("balanced","path")):
                self.assertEqual(b["adaptive_clean"],n.bit_length()-1)
            self.assertEqual(b["adaptive_erasure"],b["adaptive_clean"]+1)

    def test_independent_adaptive_lower_bound(self):
        # Independent budget feasibility recursion, using actual rows and
        # sorted candidate tuples rather than the production mask planner.
        for name,n,seed in FAMILIES:
            if n>8:
                continue
            rows=fixture(name,n,seed)
            @lru_cache(None)
            def possible(ids,budget):
                if len(ids)<=1:
                    return True
                if budget==0:
                    return False
                for q in range(len(rows[0])):
                    parts=tuple(tuple(i for i in ids if rows[i][q]==r) for r in (0,1))
                    if all(parts) and all(possible(p,budget-1) for p in parts):
                        return True
                return False
            v=precheck(rows)["adaptive_clean"]
            self.assertFalse(possible(tuple(range(n)),v-1))
            self.assertTrue(possible(tuple(range(n)),v))

    def test_independent_fixed_bound(self):
        for name,n,seed in FAMILIES:
            if n>8:
                continue
            rows=fixture(name,n,seed)
            valid=[qs for k in range(1,len(rows[0])+1)
                   for qs in combinations(range(len(rows[0])),k)
                   if len({tuple(r[q] for q in qs) for r in rows})==n]
            self.assertEqual(min(map(len,valid)),len(fixed_optimum(rows,0)))
            for q in range(len(rows[0])):
                self.assertTrue(any(sum(x!=y for x,y in zip(a,b))==1 and a[q]!=b[q]
                                    for a,b in combinations(rows,2)))

    def test_representation_and_program_tampering(self):
        for name,n,seed in FAMILIES:
            rows=fixture(name,n,seed)
            tree=acquire_tree(rows)
            self.assertTrue(verify_tree(rows,tree))
            p=structural_compile(rows,tree)
            self.assertEqual(p,balanced_compile(rows))
            self.assertEqual(verify_program(rows,p)["leaves"],n)
            bad=copy.deepcopy(tree)
            bad["edges"][0][2]=bad["edges"][0][1]
            with self.assertRaises(ValueError):
                verify_tree(rows,bad)
            bad=copy.deepcopy(p)
            bad["branches"][0]={"model":n}
            with self.assertRaises(ValueError):
                verify_program(rows,bad)
        self.assertIsNone(acquire_tree(((0,0),(0,1),(1,0),(1,1))))
        self.assertEqual(precheck(((0,0),(0,1),(1,0),(1,1)))["status"],"NO_GAP")
        with self.assertRaises(Exhausted):
            Exact(fixture(*FAMILIES[0]),cap=1).compile()

    def test_coverage_and_erasure_envelope(self):
        rows=fixture(*FAMILIES[0])
        b=precheck(rows)
        for arm in ARMS:
            for e in (0,1):
                s=session(arm,rows,e,b)
                generous=[r for r in s["records"] if r["mode"]=="generous"]
                tight=[r for r in s["records"] if r["mode"]=="tight"]
                self.assertTrue(all(r["verification"]=="EVALUATION_MATCH" for r in generous))
                if arm!="fixed":
                    self.assertTrue(all(r["verification"]=="EVALUATION_MATCH" for r in tight))
                else:
                    self.assertTrue(any(r["verification"]=="ABSTAIN" for r in tight))
        p=balanced_compile(rows)
        r=run(rows,"balanced",lambda q:None,1,3,p)
        self.assertEqual(r["status"],"OUTSIDE_ENVELOPE")
        self.assertEqual(audit(rows,r,0),"ABSTAIN")
        r=run(rows,"balanced",lambda q:rows[0][q],0,3,p)
        self.assertEqual(audit(rows,r,1),"EVALUATION_MISMATCH")
        r["trace"][0]["after"]+=1
        r["sha256"]=digest({k:v for k,v in r.items() if k!="sha256"})
        with self.assertRaises(ValueError):
            audit(rows,r,0)

    def test_executable_memory_accounting(self):
        target="scientia_x.axiom_adaptive_gap_benchmark"
        with patch(target+".sys.platform","linux"), patch("builtins.open",mock_open(read_data="VmRSS: 1234 kB\nVmHWM: 2345 kB\n")):
            self.assertEqual(proc_memory(),{"rss_kib":1234,"hwm_kib":2345})
        with patch(target+".sys.platform","linux"), patch("builtins.open",side_effect=OSError):
            self.assertEqual(proc_memory(),{"rss_kib":None,"hwm_kib":None})

    def test_isolated_worker(self):
        rows=fixture(*FAMILIES[0])
        r=isolated("structural",rows,0,precheck(rows))
        self.assertGreater(r["parent_elapsed_ns"],0)
        self.assertGreater(r["total_cpu_ns"],0)
        self.assertIn("initial_memory",r)
        self.assertIn("rusage_peak_rss_kib",r)
        if r["peak_rss_kib"] is not None:
            self.assertGreater(r["peak_rss_kib"],0)
        self.assertTrue(all(t["verification"]=="EVALUATION_MATCH" for t in r["records"]))

if __name__=="__main__":
    unittest.main()
