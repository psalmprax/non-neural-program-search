from scientia_x.omega_qdc_scalable import reed_muller_reduce,discover_graph_codes
from scientia_x.omega_qdc_angle import propose_rz

def test_rank_four_identity_discovery_and_graph_search():
    r,m=reed_muller_reduce({i:1 for i in range(1,16)},4,steps=8,seed=12)
    assert not r and m
    q=discover_graph_codes(5,seed=182,budget=1500)
    assert q['candidates'] and q['distinct']<=1500

def test_angle_search_has_finite_candidates():
    r=propose_rz(1,7,depth=4,top=3)
    assert r['library_size']>20 and len(r['proposals'])==3
