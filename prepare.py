from pathlib import Path
import shutil
root=Path('sources/open-darts')
for name in ('dependencies/darts-flash','dependencies/opm_cpg'):
 if not (Path('build')/name).exists():shutil.copytree(Path('sources')/name,Path('build')/name)
assert (root/'thirdparty/MshIO/CMakeLists.txt').is_file()
dest=Path("build/open-darts")
if not dest.exists():shutil.copytree(root,dest)
def replace(p,token,value):
 assert p.count(token)==1, token
 return p.replace(token,value)
file=root/'CMakeLists.txt'
p=replace(file.read_text(),'set(CMAKE_INSTALL_RPATH "$ORIGIN;$ORIGIN/linear_solvers")','''# Apple silicon packaging, 2026-12-20. Use bundled OpenMP and relative dylib locations.
set(CMAKE_BUILD_WITH_INSTALL_RPATH TRUE)
set(CMAKE_INSTALL_RPATH "@loader_path;@loader_path/linear_solvers;@loader_path/..")''')
pos=p.index('elseif (CMAKE_CXX_COMPILER_ID MATCHES "Clang")')
q=p[pos:]
q=replace(q,'list(APPEND opendarts_cxx_compiler_flags "$<$<NOT:$<COMPILE_LANGUAGE:CUDA>>:-fopenmp>")','list(APPEND opendarts_cxx_compiler_flags "-Xpreprocessor" "-fopenmp")')
q=replace(q,'list(APPEND opendarts_cxx_linker_flags "-fopenmp")','list(APPEND opendarts_cxx_linker_flags "-lomp")')
(dest/file.name).write_text(p[:pos]+q)
p=(root/'pyproject.toml').read_text().replace("darts = ['*.pyd',","darts = ['*.dylib', '*.pyd',").replace('"darts.linear_solvers" = [','"darts.linear_solvers" = [\'*.dylib\', ')
(dest/'pyproject.toml').write_text(p)
for filename in ('discretizer/src/mech_discretizer.cpp','discretizer/src/approximation.h'):
 p=(root/filename).read_text()
 if filename.endswith('cpp'):
  assert p.count('template class MechDiscretizer<')==2
  p=p.replace('template class MechDiscretizer<','template class dis::MechDiscretizer<')
 else:
  for i in [1,2]:p=replace(p,f'nb{i} = ap{i}.n_block;',f'nb{i} = LinearApproximation<VarNames{i}...>::n_block;')
 (dest/filename).write_text('// Apple Clang C++20 name qualification, 2026-12-20.\n'+p)
import re
for path in ('CMakeLists.txt','linear_solvers/CMakeLists.txt','discretizer/CMakeLists.txt','engines/CMakeLists.txt'):
 src=dest/path
 p,count=re.subn(r'cmake_host_system_information\(RESULT (\w+) QUERY HOSTNAME\)',r'set(\1 "apple-arm64")',src.read_text())
 assert count==1
 src.write_text(p)
filename='engines/src/mech/pm_discretizer.cpp'
p=(root/filename).read_text()
rows=p.splitlines(keepends=True)
for line in [966,2015]:
 assert '-= frac_grad_mult(' in rows[line-1] and ');' in rows[line+1]
 rows[line-1]=rows[line-1].replace('-= frac_grad_mult(','-= std::valarray<value_t>(frac_grad_mult(')
 rows[line+1]=rows[line+1].replace(');','));')
(dest/filename).write_text('// Apple libc++ C++20 proxy conversion, 2026-12-20. Materialise the RHS slice before subtraction.\n'+''.join(rows))

vfile='linear_solvers/src/version.cpp.in'
(dest/vfile).write_text(replace((root/vfile).read_text(),'@opendarts_SOURCE_DIR@','open-darts-2.1.0'))
# Apple clang + libc++: avoid raising an exception for the second occurrence
# of the same (platform, type, dimension, operator count) exposure.
file='interpolation/pybind11/py_interpolator_exposer.hpp'
p=replace((root/file).read_text(),'    std::string f_typename = typeid(f_t).name();','''    // Mac packaging, 2026-12-20. Reuse an identical Python class only.
    if (py::hasattr(m, name.c_str())) {
      py::object existing = m.attr(name.c_str());
      if (existing.is(py::type::of<interpolator_class>())) return;
      throw std::runtime_error("Conflicting interpolator binding: " + name);
    }
    std::string f_typename = typeid(f_t).name();''')
(dest/file).write_text(p)
file='interpolation/pybind11/CMakeLists.txt'
p=replace((root/file).read_text(),'pybind11_add_module(interpolators','''# Mac packaging, 2026-12-20. Keep all specialisations and use regular object files.
set(CMAKE_INTERPROCEDURAL_OPTIMIZATION OFF)
pybind11_add_module(interpolators''')
(dest/file).write_text(p)
# Avoid a dynamic static-initialisation order dependency across translation units.
file='discretizer/src/mech_discretizer.cpp'
table=(root/'discretizer/src/mech_discretizer.h').read_text()
assert '{ POROELASTIC, ND + 1 }' in table and '{ THERMOPOROELASTIC, ND + 2 }' in table
src=dest/file
p=replace(src.read_text(),'const uint8_t MechDiscretizer<MODE>::n_unknowns = N_UNKNOWNS.at(MODE);','''// Mac packaging, 2026-12-20. Same two block sizes as N_UNKNOWNS, constant initialisation.
const uint8_t MechDiscretizer<MODE>::n_unknowns = ND + (MODE == POROELASTIC ? 1 : 2);''')
src.write_text(p)
# Keep exception unwinding available for ARM64 Python bindings.
src=dest/'CMakeLists.txt'
p=replace(src.read_text(),'set(opendarts_cxx_linker_flags "-Wl,-no_compact_unwind")','set(opendarts_cxx_linker_flags "") # Apple silicon, 2026-12-20')
src.write_text(p)
