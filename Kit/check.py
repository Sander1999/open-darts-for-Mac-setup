import importlib.metadata
import platform
import sys

import darts.engines
import darts.discretizer
import darts.interpolators
import dartsflash.libflash
import opmcpg._cpggrid as grid

assert sys.version_info[:2] == (3, 11)
assert platform.machine() == 'arm64'
cube = grid.process_cpg_grid(
    grid.index_vector([1, 1, 1]),
    grid.value_vector([0, 0, 0, 0, 0, 1, 1, 0, 0, 1, 0, 1,
                       0, 1, 0, 0, 1, 1, 1, 1, 0, 1, 1, 1]),
    grid.value_vector([0, 0, 0, 0, 1, 1, 1, 1]),
    grid.index_vector([1]), 0.0, '',
)
assert (cube.number_of_cells, cube.number_of_faces, cube.number_of_nodes) == (1, 6, 8)
assert abs(cube.cell_volumes[0] - 1.0) < 1e-12
for name in ('open-darts', 'open-darts-flash', 'opmcpg'):
    print(name, importlib.metadata.version(name))
print('Native imports and unit-cube grid check passed.')
import darts.linear_solvers.linear_solvers
import darts.physics.geomechanics.nucleus_of_strain._proxygeomech
from pathlib import Path
assert sys.version_info[:3]==(3,11,16)
for name,version in [('open-darts','2.1.0'),('opmcpg','1.0.0'),('open-darts-flash','0.14.0')]:
    assert importlib.metadata.version(name)==version
for module in (darts.engines,darts.discretizer,darts.interpolators,darts.linear_solvers.linear_solvers,
               darts.physics.geomechanics.nucleus_of_strain._proxygeomech,dartsflash.libflash,grid):
    assert Path(module.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
print('All seven native imports are inside the selected ARM64 interpreter.')
