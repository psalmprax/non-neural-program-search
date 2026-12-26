import unittest
from scientia_x.artcog_proposer_scoring import score_programs
from scientia_x.proposer_benchmark import TARGETS,_build_task
from scientia_x.proposers import _exact_size_expressions,_training_mse
from scientia_x.artcog_structure import _bits
class ProductionScoreTests(unittest.TestCase):
    def test_existing_benchmark_grammar(self):
        for i,(name,prog) in enumerate(TARGETS):
            task,*_=_build_task(i,name,prog,seed=20261208,replicate=0)
            bank=tuple(p for space in _exact_size_expressions(task,(-1,0,1),('add','sub','mul'),5) for p in space)
            expected=tuple(_training_mse(task,p) for p in bank)
            for k in (64,128):self.assertEqual(tuple(map(_bits,score_programs(task,bank,chunk_size=k,force_live=True))),tuple(map(_bits,expected)))
    def test_division_fallback(self):
        task,*_=_build_task(0,*TARGETS[0],seed=20261208,replicate=0)
        bank=(('div',('var','x'),('const',0)),('div',('var','x'),('const',2)))
        self.assertEqual(score_programs(task,bank,force_live=True),tuple(_training_mse(task,p) for p in bank))
    def test_routing(self):
        from scientia_x.proposers import DiscoveryProblem
        task,*_=_build_task(0,*TARGETS[0],seed=20261208,replicate=0)
        bank=tuple(p for space in _exact_size_expressions(task,(-1,0,1),('add','sub','mul'),5) for p in space)
        info={};score_programs(task,bank,statistics_out=info);self.assertEqual(info['route'],'scalar')
        larger=DiscoveryProblem('large',task.variable_names,task.train_x*4,task.train_y*4,target_name=task.target_name)
        expected=tuple(_training_mse(larger,p) for p in bank)
        self.assertEqual(tuple(map(_bits,score_programs(larger,bank,statistics_out=info))),tuple(map(_bits,expected)))
        self.assertEqual(info['route'],'chunked_live')
