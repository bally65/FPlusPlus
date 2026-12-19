"""Build the standalone lab from a checked public FPlusPlus tree."""
import argparse,base64,hashlib,html,json,subprocess as sp,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('repository',type=Path)
p.add_argument('--verify',action='store_true')
args=p.parse_args()
root=args.repository.resolve()
revision='298672df4a5bea58e9b300fbbd4cae9330a53b6e'
link='https://github.com/bally65/FPlusPlus/blob/'+revision
ref=json.loads((root/'docs/results/m1/checks/feedback.json').read_text())
values={str(n):[v,ref['scipy']['references'][str(n)]['e0']]for n,v in ref['hydrogen']['energies_Ha'].items()}
source=here/'pivot.fplus'
with tempfile.TemporaryDirectory() as td:
    payload=Path(td)/'pivot.wasm'
    sp.run([root/'fpp','wasm',source,'--target','wasm32','-o',payload],check=True)
    raw=payload.read_bytes()
out=(here/'page.template').read_text()
for key,value in [('__ENGINE__',(here/'engine.js').read_text()),('__APP__',(here/'app.js').read_text()),
                  ('__FPP__',html.escape(source.read_text())),('__ROOT__',link),('__REF__',json.dumps(values)),
                  ('__WASM__',base64.b64encode(raw).decode())]:
    if key not in out: raise ValueError(key)
    out=out.replace(key,value)
target=here/'index.html'
if args.verify:
    if target.read_text()!=out:raise ValueError('HTML differs from built output')
else:
    target.write_text(out)
print('Wasm',len(raw),'bytes',hashlib.sha256(raw).hexdigest())
print('HTML',len(out.encode()),'bytes',hashlib.sha256(out.encode()).hexdigest())
