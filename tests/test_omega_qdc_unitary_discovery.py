from scientia_x.omega_qdc_unitary import combine,compatible_blocks,clifford_frame

def test_commuting_cancellation_and_block_boundaries():
    assert combine([('XX',1),('ZZ',2),('XX',7)])==[('ZZ',2)]
    assert combine([('XI',1),('ZI',2),('XI',7)])==[('XI',1),('ZI',2),('XI',7)]
    assert len(list(compatible_blocks([('XX',1),('XI',2),('ZZ',3)])))==2

def test_signed_frame():
    r,f,k=clifford_frame(1,[('X',0),('T',0)])
    assert r==[('Z',7)] and f==(('X',0),) and k==1
    r,f,k=clifford_frame(1,[('S',0),('H',0),('T',0)])
    assert r==[('Y',7)] and k==1
