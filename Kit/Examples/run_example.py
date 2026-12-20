"""One simulated day of the upstream v2.1.0 two-phase benchmark."""
import argparse, importlib.metadata as md, importlib.util, json, os, platform, subprocess, sys
from pathlib import Path
from datetime import datetime
import h5py
import numpy as np
from darts.engines import set_num_threads

BASE = Path(__file__).resolve().parent

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path)
    parser.add_argument("--reference",type=Path,help="Optional reference for the bundled installation test")
    args=parser.parse_args()
    default=BASE/"outputs"/"two_phase_example"
    out=(args.out or default).absolute()
    if args.out is None and out.exists():
        out=out.with_name(out.name+"-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True,exist_ok=False)
    os.chdir(out)
    spec=importlib.util.spec_from_file_location("darts_example_model", BASE/"open-darts/models/2ph_do/model.py")
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    set_num_threads(2)
    model=m.Model()
    model.init()
    model.set_output(output_folder=str(out))
    result=model.run(1.0, verbose=0)
    state=np.asarray(model.physics.engine.X)
    day=float(model.physics.engine.t)
    steps=int(model.nonlinear_solver.stats.n_timesteps_total)
    cells=int(model.reservoir.mesh.n_res_blocks)
    if result!=0 or abs(day-1)>1.e-10 or steps<=0 or cells!=100 or not np.isfinite(state).all():
        raise RuntimeError("Two-phase test did not reach a finite 100-cell solution at one day")
    with h5py.File(out/"reservoir_solution.h5") as h:
        x=h["dynamic/X"][:]
        if x.shape!=(2,100,2) or not np.isfinite(x).all():raise RuntimeError("Unexpected state history")
        np.testing.assert_allclose(h["dynamic/time"][:],[0.,1.],rtol=0,atol=1.e-10)
        np.testing.assert_allclose(x[-1].reshape(-1),state[:200],rtol=1.e-10,atol=1.e-12)
    summary=dict(open_darts_version=md.version("open-darts"),python_executable=sys.executable,
        architecture=platform.machine(),model="open-DARTS v2.1.0 models/2ph_do",reservoir_cells=cells,
        simulated_days=day,timesteps=steps,finite_state=True,pressure_range_bar=[float(x[-1,:,0].min()),float(x[-1,:,0].max())])
    if args.reference:
        ref=np.asarray(json.loads(args.reference.read_text()),dtype=np.float64)
        np.testing.assert_allclose(state,ref,rtol=1.e-7,atol=1.e-9)
        summary.update(max_absolute_difference=float(np.max(np.abs(state-ref))),checked_values=int(state.size))
    (out/"verification.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    subprocess.run([sys.executable,"-IB",str(BASE/"plot_results.py"),str(out)],check=True)
    if not (out/"figures/two_phase_profiles.png").is_file():raise RuntimeError("Figure missing")
    print("Verified",summary,flush=True)
    print("Output",out)

if __name__=="__main__":main()
