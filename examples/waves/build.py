#!/usr/bin/env python3
"""Compile both WebAssembly variants and embed them into a single offline page."""
from pathlib import Path
import base64,html,subprocess,sys,tempfile
here=Path(__file__).resolve().parent
root=here.parents[1]
shell=(here/'index.template.html').read_text().replace('__SOURCE__',html.escape((here/'step.fplus').read_text()))
code=(here/'engine.js').read_text()+'\n'+(here/'view.js').read_text()
with tempfile.TemporaryDirectory()as folder:
    for mode,token in [('wasm32','__BASIC__'),('wasm32-simd','__SIMD__')]:
        binary=Path(folder)/(mode+'.wasm')
        subprocess.run([root/'fpp','wasm',here/'step.fplus','--target',mode,'-o',binary],check=True)
        code=code.replace(token,base64.b64encode(binary.read_bytes()).decode())
if '</script' in code.lower():raise ValueError('unexpected closing script tag')
out=Path(sys.argv[1]) if len(sys.argv)>1 else here/'index.html'
out.write_text(shell+'\n<script>\n'+code+'\n</script>\n</body>\n</html>\n')
print(out.name,out.stat().st_size,"bytes")
