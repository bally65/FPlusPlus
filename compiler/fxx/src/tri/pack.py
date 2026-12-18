"""Build-time only. Serialize a constant projection using Apple's Core ML tools."""
import sys, pathlib, numpy as np
import coremltools as ct
from coremltools.converters.mil import Builder as mb
from coremltools.converters.mil.mil import types
from coremltools.models.compute_plan import MLComputePlan
shape,weights,folder=sys.argv[1:4]
m,k,n,c,g,h=map(int,pathlib.Path(shape).read_text().split())
w=np.fromfile(weights,dtype='<f4').reshape(k,n)
if sys.argv[4:]==['adaptive']:
    if not np.isfinite(w).all():sys.exit('nonfinite weights')
    # Outside the FP16 guard this candidate is never used. Keep the CPU/GPU weights untouched.
    if np.max(np.abs(w))>4: w=np.zeros_like(w)
elif not np.all(np.isin(w,(-1,0,1))):sys.exit('expected ternary weights {-1,0,1}')
weight=np.ascontiguousarray(w.T[:,:,None,None],dtype=np.float16)
@mb.program(input_specs=[mb.TensorSpec(shape=(1,h,1,k),dtype=types.fp32)],opset_version=ct.target.macOS15)
def proj(x):
    f=mb.cast(x=x,dtype="fp16")
    y=mb.conv(x=mb.transpose(x=f,perm=[0,3,2,1]),weight=weight)
    y=mb.transpose(x=y,perm=[0,3,2,1])
    return mb.cast(x=y,dtype="fp32",name="result")
model=ct.convert(proj,convert_to='mlprogram',minimum_deployment_target=ct.target.macOS15,
    compute_units=ct.ComputeUnit.CPU_AND_NE)
plan=MLComputePlan.load_from_path(model.get_compiled_model_path(),compute_units=ct.ComputeUnit.CPU_AND_NE)
preferred=False
for op in plan.model_structure.program.functions['main'].block.operations:
    if op.operator_name!='const':
        usage=plan.get_compute_device_usage_for_mlprogram_operation(op)
        if usage and op.operator_name.split('.')[-1]=='conv':
            preferred=type(usage.preferred_compute_device).__name__=='MLNeuralEngineComputeDevice'
        print('operation:',op.operator_name,'preferred:',type(usage.preferred_compute_device).__name__ if usage else 'unknown')
model.save(str(pathlib.Path(folder)/'fxproj.mlpackage'))

if sys.argv[4:]==['adaptive']:
    (pathlib.Path(folder)/'placement.txt').write_text('1' if preferred else '0')
