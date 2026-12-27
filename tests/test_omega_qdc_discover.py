from scientia_x.omega_qdc_discover import anf_from_table,algebraic_network,sparse_output_frame,propose
def test_recover_polynomials_and_frames():
    assert anf_from_table(2,8)==(3,)
    p=propose([8,8],2,orders=2)
    assert p['polynomials']==((3,),(3,))
    c=algebraic_network(2,p['polynomials'])
    assert c['and_count']==1 and c['outputs'][0]==c['outputs'][1]
    f=sparse_output_frame(2,[8,8]);assert sorted(f['tables'])==[0,8] and len(f['steps'])==1
