from concurrent.futures import ThreadPoolExecutor
from threading import Event
import sqlite3
import pytest
from scientia_x.release_authority import ReleaseAuthority

PIN='a'*64

def test_shared_authority_one_release(tmp_path):
    path=tmp_path/'release.db'
    gates=[ReleaseAuthority(path,domain='lab') for _ in range(4)]
    reads=[]
    def attempt(i):
        try:
            return gates[i%4].release('unit',PIN,verify=lambda:True,load=lambda:reads.append(i) or 1)
        except ValueError:
            return 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(attempt,range(32)))==1
    assert len(reads)==1
    assert ReleaseAuthority(path,domain='lab').reserved('unit')
    with pytest.raises(ValueError,match='already reserved'):
        gates[0].release('unit','b'*64,verify=lambda:True,load=lambda:pytest.fail('duplicate'))


def test_revocation_before_access_burns(tmp_path):
    g=ReleaseAuthority(tmp_path/'gate',domain='lab')
    state={'valid':True}
    g.update_policy(lambda:state.update(valid=False))
    with pytest.raises(ValueError,match='denied'):
        g.release('unit',PIN,verify=lambda:state['valid'],load=lambda:pytest.fail('revoked'))
    assert g.reserved('unit')
    g.update_policy(lambda:state.update(valid=True))
    with pytest.raises(ValueError,match='reserved'):
        g.release('unit',PIN,verify=lambda:True,load=lambda:pytest.fail('retry'))


def test_policy_update_serializes_with_loader(tmp_path):
    path=tmp_path/'gate';g=ReleaseAuthority(path,domain='lab');other=ReleaseAuthority(path,domain='lab')
    entered, finish, attempted, updated=Event(),Event(),Event(),Event()
    state={'valid':True}
    def load():
        entered.set(); assert finish.wait(3);assert state['valid'];return 7
    def update():
        attempted.set()
        other.update_policy(lambda:state.update(valid=False))
        updated.set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        f=pool.submit(g.release,'unit',PIN,verify=lambda:state['valid'],load=load)
        assert entered.wait(3)
        u=pool.submit(update);assert attempted.wait(3)
        try:
            assert not updated.wait(.1)
        finally:
            finish.set()
        assert f.result()==7;u.result()
    assert updated.is_set() and not state['valid']


def test_failure_after_reservation_no_retry(tmp_path):
    path=tmp_path/'gate';g=ReleaseAuthority(path,domain='lab')
    def failed():
        raise RuntimeError('interrupted')
    with pytest.raises(RuntimeError):
        g.release('unit',PIN,verify=lambda:True,load=failed)
    reopened=ReleaseAuthority(path,domain='lab')
    assert reopened.reserved('unit')
    with pytest.raises(ValueError,match='reserved'):
        reopened.release('unit',PIN,verify=lambda:True,load=lambda:pytest.fail('retry'))


def test_schema_domain_and_malformed(tmp_path):
    path=tmp_path/'gate';g=ReleaseAuthority(path,domain='lab')
    with pytest.raises(ValueError,match='domain'):
        ReleaseAuthority(path,domain='other')
    with pytest.raises(ValueError,match='invalid'):
        g.release('bad unit',PIN,verify=lambda:True,load=lambda:None)
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE unexpected(x INTEGER)')
    with pytest.raises(ValueError,match='schema'):
        g.release('unit',PIN,verify=lambda:True,load=lambda:None)


def test_verify_exception_burns_without_read(tmp_path):
    g=ReleaseAuthority(tmp_path/'gate',domain='lab')
    def failed():
        raise ValueError('witness unavailable')
    with pytest.raises(ValueError,match='witness'):
        g.release('unit',PIN,verify=failed,load=lambda:pytest.fail('read'))
    assert g.reserved('unit')


def test_policy_change_between_reservation_and_final_check(tmp_path):
    path=tmp_path/'gate';reserved,proceed=Event(),Event();state={'valid':True}
    class Paused(ReleaseAuthority):
        def _reserve(self,*args):
            super()._reserve(*args)
            reserved.set();assert proceed.wait(3)
    g=Paused(path,domain='lab');other=ReleaseAuthority(path,domain='lab')
    with ThreadPoolExecutor(max_workers=1) as pool:
        f=pool.submit(g.release,'unit',PIN,verify=lambda:state['valid'],load=lambda:pytest.fail('revoked'))
        assert reserved.wait(3)
        try:
            other.update_policy(lambda:state.update(valid=False))
        finally:
            proceed.set()
        with pytest.raises(ValueError,match='denied'):
            f.result()
    assert other.reserved('unit')


def test_process_death_after_reservation(tmp_path):
    import os, subprocess, sys
    path=tmp_path/'gate';marker=tmp_path/'read'
    g=ReleaseAuthority(path,domain='lab')
    script='''
import os,sys
from pathlib import Path
from scientia_x.release_authority import ReleaseAuthority
g=ReleaseAuthority(sys.argv[1],domain='lab')
def load():
    Path(sys.argv[2]).write_text('read attempted')
    os._exit(73)
g.release('unit','a'*64,verify=lambda:True,load=load)
'''
    child=subprocess.run([sys.executable,'-c',script,str(path),str(marker)],timeout=10,
                         env=dict(os.environ,PYTHONPATH=str(__import__('pathlib').Path(__file__).parent)))
    assert child.returncode==73 and marker.read_text()=='read attempted'
    assert g.reserved('unit')
    with pytest.raises(ValueError,match='reserved'):
        g.release('unit',PIN,verify=lambda:True,load=lambda:pytest.fail('crash retry'))


def test_cross_process_one_read(tmp_path):
    import os, subprocess, sys
    from pathlib import Path
    path=tmp_path/'gate';g=ReleaseAuthority(path,domain='lab')
    marker=tmp_path/'reads'
    script='''
import sys
from scientia_x.release_authority import ReleaseAuthority
g=ReleaseAuthority(sys.argv[1],domain='lab')
def load():
    with open(sys.argv[2],'a') as f: f.write('read\\n')
    return 1
try: g.release('unit','a'*64,verify=lambda:True,load=load)
except ValueError: sys.exit(10)
'''
    env=dict(os.environ,PYTHONPATH=str(Path(__file__).parent))
    ps=[subprocess.Popen([sys.executable,'-c',script,str(path),str(marker)],env=env) for _ in range(8)]
    try:
        codes=[p.wait(timeout=10) for p in ps]
    finally:
        for p in ps:
            if p.poll() is None: p.kill();p.wait()
    assert sorted(codes)==[0]+[10]*7
    assert marker.read_text()=='read\n' and g.reserved('unit')
