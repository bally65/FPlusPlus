"""Build Core ML and raw Metal/CPU layouts from one F++ FAD1 checkpoint."""
from pathlib import Path
import argparse
import hashlib
import sys
import json
import numpy as np
import coremltools as ct
from coremltools.converters.mil import Builder as mb
from coremltools.converters.mil.mil import types
from coremltools.models.compute_plan import MLComputePlan
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"vision"))
from checkpoint import unpack

p=argparse.ArgumentParser()
p.add_argument("checkpoint",type=Path)
p.add_argument("out",type=Path)
p.add_argument("--rows",type=int,default=1024,choices=[128,256,512,1024,2048,4096])
args=p.parse_args()
params,steps=unpack(args.checkpoint)
a,b=params[0].shape[1],params[1].shape[1]
if steps!=1760 or (a,b) not in {(128,64),(512,256)} or [v.shape for v in params]!=[(784,a),(a,b),(b,10),(1,a),(1,b),(1,10)]:
    raise ValueError("requires the trained vision example")
root=args.out
root.mkdir(parents=True,exist_ok=False)
weights=[np.ascontiguousarray(p.T[:,:,None,None],dtype=np.float16) for p in params[:3]]
biases=[p.ravel().astype(np.float16) for p in params[3:]]
with (root/"vision.bin").open("xb") as f:
    for tensor in params:
        f.write(tensor.astype("<f4").tobytes())


@mb.program(input_specs=[mb.TensorSpec(shape=(1,args.rows,1,784),dtype=types.fp32)],opset_version=ct.target.macOS15)
def vision(x):
    y=mb.transpose(x=mb.cast(x=x,dtype="fp16"),perm=[0,3,2,1])
    for i in range(3):
        y=mb.conv(x=y,weight=weights[i],bias=biases[i])
        if i<2:
            y=mb.relu(x=y)
    return mb.cast(x=mb.transpose(x=y,perm=[0,3,2,1]),dtype="fp32",name="result")


model=ct.convert(vision,convert_to="mlprogram",minimum_deployment_target=ct.target.macOS15,
                 compute_units=ct.ComputeUnit.CPU_AND_NE)
model.save(str(root/"vision.mlpackage"))
plan=MLComputePlan.load_from_path(model.get_compiled_model_path(),compute_units=ct.ComputeUnit.CPU_AND_NE)
ops=[]
for op in plan.model_structure.program.functions["main"].block.operations:
    if op.operator_name=="const":
        continue
    usage=plan.get_compute_device_usage_for_mlprogram_operation(op)
    ops.append((op.operator_name,type(usage.preferred_compute_device).__name__ if usage else "unknown"))
x=np.random.default_rng(881472).random((args.rows,784),dtype=np.float32)
pred=model.predict({"x":x[None,:,None,:]})["result"][0,:,0,:].astype(np.float32)
ref=x
for i in range(3):
    ref=ref@params[i]+params[i+3]
    if i<2:
        ref=np.maximum(ref,0)
error=float(np.linalg.norm(pred-ref)/np.linalg.norm(ref))
if not error<0.01:
    raise ValueError(f"Core ML conversion relative error {error}")
metadata=dict(rows=args.rows,h1=a,h2=b,plan=ops,probe_relative_l2=error,
              blob_sha256=hashlib.sha256((root/"vision.bin").read_bytes()).hexdigest(),
              checkpoint_sha256=hashlib.sha256(args.checkpoint.read_bytes()).hexdigest())
(root/"layout.json").write_text(json.dumps(metadata,indent=2)+"\n")
(root/"rows").write_text(str(args.rows)+"\n")
print("Core ML plan",ops,"relative L2",error)
