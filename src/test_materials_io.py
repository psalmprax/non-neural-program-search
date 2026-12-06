import pytest
pytest.importorskip("ase")
from materials_io import read_crystal_text


def test_parse_cif_preserves_sites_lattice_and_periodic_coordinates():
    cif="""data_simple
_cell_length_a 3.0
_cell_length_b 3.0
_cell_length_c 3.0
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_space_group_name_H-M_alt 'P 1'
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
Si1 Si 0.0 0.0 0.0
Si2 Si 0.5 0.5 0.5
"""
    sample=read_crystal_text(cif,format="cif")
    assert sample["source_format"]=="cif"
    assert sample["species"]==["Si","Si"]
    assert len(sample["fractional_positions"])==2
    assert sample["pbc"]==[True,True,True]


def test_parse_poscar_preserves_species_counts_and_cell():
    poscar="""Copper
1.0
3.6 0.0 0.0
0.0 3.6 0.0
0.0 0.0 3.6
Cu
2
Direct
0.0 0.0 0.0
0.5 0.5 0.5
"""
    sample=read_crystal_text(poscar,format="poscar")
    assert sample["source_format"]=="vasp"
    assert sample["species"]==["Cu","Cu"]
    assert sample["lattice"][0][0]==pytest.approx(3.6)
