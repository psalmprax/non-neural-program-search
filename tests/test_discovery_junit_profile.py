import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('compare', Path(__file__).resolve().parents[1] /
                                              'scripts' / 'compare_discovery_junit.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ProfileTests(unittest.TestCase):
    def test_matched_and_split(self):
        with tempfile.TemporaryDirectory() as d:
            a,b,c = (Path(d)/n for n in ('a.xml','b.xml','c.xml'))
            def write(p, rows):
                p.write_text('<testsuite>'+''.join(
                    f'<testcase classname="m" name="{name}" time="{t}"/>'
                    for name,t in rows)+'</testsuite>')
            write(a,[('x',1),('y',2)])
            write(b,[('x',4)])
            write(c,[('y',5),('new',1)])
            r=mod.compare([a],[b,c])
            self.assertEqual((r['matched'],r['before_s'],r['after_s'],r['delta_s']),(2,3,9,6))
            self.assertEqual(r['after_only'],[('m','new')])

    def test_fail_closed_controls(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=(Path(d)/n for n in ('a.xml','b.xml'))
            a.write_text('<testsuite><testcase classname="m" name="n" time="1"/></testsuite>')
            for raw in ('<testsuite/>',
                        '<testsuite errors="1"><testcase classname="m" name="n" time="1"/></testsuite>',
                        '<testsuite><testcase classname="m" name="n" time="nan"/></testsuite>',
                        '<testsuite><testcase classname="m" name="n" time="1"><skipped/></testcase></testsuite>',
                        '<testsuite><testcase classname="m" name="n" time="1"/><testcase classname="m" name="n" time="2"/></testsuite>'):
                with self.subTest(raw=raw):
                    b.write_text(raw)
                    with self.assertRaises(ValueError):
                        mod.compare([a],[b])
