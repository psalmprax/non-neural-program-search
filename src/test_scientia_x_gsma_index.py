import random
import unittest
from scientia_x.gsma_index import Object, StructuralIndex, WorkLimit


class StructuralTests(unittest.TestCase):
    def test_dependency_closure_and_signature(self):
        items = [Object('root','Q:poly',('x','y'),('hidden',)),
                 Object('hidden','evidence',(),('deep',)), Object('deep','proof'),
                 Object('a','Q:poly',('x','y'),('aux',)), Object('aux','Q:tensor'),
                 Object('b','Q:poly',('x',)), Object('wrong','R:poly',('x','y'))]
        out = StructuralIndex(items).select('root',k=1)
        self.assertEqual(out['mandatory'],['deep','hidden','root'])
        self.assertEqual(out['optional'],[{'id':'a','shared_tags':2}])
        self.assertEqual(out['closure'],['a','aux','deep','hidden','root'])
        self.assertEqual(out['deferred_matches'],1)
        self.assertEqual(out['not_selected_objects'],2)
        self.assertEqual(StructuralIndex(items[::-1]).select('root',k=1),out)

    def test_bounded_failure_no_partial_closure(self):
        items = [Object('a','Q',('x',),('b',)),Object('b','Q',('x',))]
        with self.assertRaises(WorkLimit): StructuralIndex(items,max_work=1)
        out = StructuralIndex(items).select('a',max_work=1)
        self.assertEqual(out['status'],'UNRESOLVED')
        self.assertNotIn('closure',out)
        self.assertNotIn('optional',out)

    def test_invalid_snapshots(self):
        for items in ([Object('a','Q',requires=('b',))],
                      [Object('a','Q',requires=('a',))],
                      [Object('a','Q',requires=('b',)),Object('b','Q',requires=('a',))],
                      [Object('a','Q'),Object('a','Q')]):
            with self.assertRaises(ValueError): StructuralIndex(items)
        with self.assertRaises(ValueError): Object('a','Q',('x','x'))

    def test_index_matches_exhaustive_reference(self):
        rng = random.Random(17047)
        for _ in range(100):
            nodes = [Object(str(i),rng.choice(('Q','R')),tuple(rng.sample('abcdef',3)))
                     for i in range(40)]
            anchor=nodes[0]
            expected=sorted([(len(set(x.tags)&set(anchor.tags)),x.identifier) for x in nodes[1:]
                             if x.signature==anchor.signature and set(x.tags)&set(anchor.tags)],
                            key=lambda x:(-x[0],x[1]))[:5]
            out=StructuralIndex(nodes).select('0',k=5)
            self.assertEqual([(x['shared_tags'],x['id']) for x in out['optional']],expected)

    def test_sparse_postings_and_zero_optional(self):
        nodes=[Object('root','Q',('rare',)),Object('match','Q',('rare',))]
        nodes += [Object(str(i),'Q',(f'tag{i}',)) for i in range(1000)]
        idx=StructuralIndex(nodes)
        out=idx.select('root',k=1,max_work=16)
        self.assertEqual(out['closure'],['match','root'])
        self.assertLess(out['work'],16)
        self.assertEqual(idx.select('root',k=0)['closure'],['root'])

if __name__=='__main__': unittest.main()
