"""A real stdio JSON-RPC client. No editor, network or Python LSP library."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,os,selectors,subprocess as sp,sys,time,statistics

ROOT=Path(__file__).resolve().parents[4]
FPP=ROOT/"fpp"
sp.run([FPP,"lsp","--build-only"],check=True,stdout=sp.DEVNULL,timeout=180)
latencies=[]

def exercise(folder):
    app=folder/"main.fplus"
    lib=folder/"helpers.fplus"
    lib.write_text("def stale(x):\n    return x\n")
    app.write_text("# unsaved editor text must never overwrite this file\n")
    uri,helper=app.as_uri(),lib.as_uri()
    helper_code="def twice(x: i64) -> i64:\n    return x*2\n"
    source=('import helpers as h\n'
            'from helpers import twice as pair\n'
            'def group(x: i64) -> i64:\n'
            '    y=h.twice(x)\n'
            '    return pair(y)\n'
            'def second(x: i64) -> i64:\n'
            '    return x+1\n'
            'x=i64(3)\n'
            'print("🙂 x twice", h.twice(x)) # x and twice\n'
            'print(group(x))\n')
    err=folder/"diagnostics.txt"
    # Directories under /var may resolve to /private/var. Reproduce the
    # same mismatch deterministically on filesystems without that alias.
    local_cache=folder/"aliased cache"
    configured=os.environ.get("FPLUS_BUILD_DIR") or (ROOT/"compiler/fxx/build/v1")
    cache=Path(configured).resolve()
    local_cache.symlink_to(cache,target_is_directory=True)
    seq=0
    with err.open("wb") as errors:
        child=sp.Popen([FPP,"lsp","--stdio","--root",folder],cwd=folder,
                       env={**os.environ,"FPLUS_BUILD_DIR":str(local_cache)},
                       stdin=sp.PIPE,stdout=sp.PIPE,stderr=errors,bufsize=0)
        waiter=selectors.DefaultSelector()
        waiter.register(child.stdout,selectors.EVENT_READ)
        pending=bytearray()
        def fill():
            if not waiter.select(timeout=24):
                raise TimeoutError((seq,err.read_text()[-1000:]))
            block=os.read(child.stdout.fileno(),65536)
            if not block:
                raise RuntimeError(("server exit",seq,child.poll(),err.read_text()[-1900:]))
            pending.extend(block)
        def receive():
            while b"\r\n\r\n" not in pending:
                fill()
            head,_,body=pending.partition(b"\r\n\r\n")
            assert head.startswith(b"Content-Length: "),head[:140]
            n=int(head.split(b":")[1])
            del pending[:len(head)+4]
            while len(pending)<n:
                fill()
            result=json.loads(bytes(pending[:n]))
            del pending[:n]
            assert result["jsonrpc"]=="2.0"
            return result
        def send(obj):
            body=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()
            header=f"Content-Length: {len(body)}\r\nContent-Type: application/vscode-jsonrpc; charset=utf-8\r\n\r\n"
            child.stdin.write(header.encode()+body)
        def request(method,params={},error=None):
            nonlocal seq
            seq+=1
            key=seq if seq%2 else "編輯"+str(seq)
            start=time.perf_counter_ns()
            send(dict(jsonrpc="2.0",id=key,method=method,params=params))
            result=receive()
            duration=(time.perf_counter_ns()-start)/1e6
            assert result.get("id")==key,(key,result)
            if error is not None:
                assert result["error"]["code"]==error,result
                return result
            assert "result" in result,(method,result)
            if method in ("textDocument/definition","textDocument/hover","textDocument/completion","textDocument/references"):
                latencies.append(duration)
            return result["result"]
        def note(method,params={}):
            send(dict(jsonrpc="2.0",method=method,params=params))
        def diagnostics(url,expected=None):
            response=receive()
            assert response.get("method")=="textDocument/publishDiagnostics",response
            assert response["params"]["uri"]==url
            items=response["params"]["diagnostics"]
            if expected is None:
                assert items==[],items
            else:
                assert items[0]["code"]==expected,items
            return items
        def at(row,col,**params):
            return dict(textDocument=dict(uri=uri),position=dict(line=row,character=col),**params)
        def symbol(row,col):
            return request("textDocument/definition",at(row,col))
        try:
            request("textDocument/hover",error=-32002)
            child.stdin.write(b"Content-Length: 1\r\n\r\n?")
            assert receive()["error"]["code"]==-32700
            result=request("initialize",dict(capabilities={},rootUri=folder.as_uri()))
            assert result["capabilities"]["positionEncoding"]=="utf-16"
            assert result["capabilities"]["textDocumentSync"]["change"]==1
            note("initialized")
            for url,text in [(helper,helper_code),(uri,source)]:
                note("textDocument/didOpen",{"textDocument":dict(uri=url,version=1,text=text,languageId="fplus")})
                diagnostics(url)
            assert symbol(3,10)["uri"]==helper
            assert symbol(4,13)["uri"]==helper
            target=symbol(8,24)
            assert target["uri"]==helper and target["range"]["start"]==dict(line=0,character=4),target
            assert symbol(8,28)["range"]["start"]["line"]==7
            assert symbol(6,11)["range"]["start"]["line"]==5
            assert symbol(8,11) is None and symbol(8,38) is None
            assert "def twice" in request("textDocument/hover",at(3,10))["contents"]["value"]
            aliases=request("textDocument/references",at(3,10,context=dict(includeDeclaration=True)))
            assert len(aliases)==6,aliases
            assert {v["uri"] for v in aliases}=={uri,helper}
            completions=request("textDocument/completion",at(3,8))
            assert [x["label"] for x in completions]==["twice"],completions
            local=request("textDocument/completion",at(4,8))
            assert {"y","x","group","pair"}<={x["label"]for x in local}
            symbols=request("textDocument/documentSymbol",dict(textDocument=dict(uri=uri)))
            assert any(x["name"]=="second" for x in symbols),symbols
            assert len(request("workspace/symbol",dict(query="twic")))==1
            selection=request("textDocument/prepareRename",at(3,12))
            assert selection==dict(start=dict(line=3,character=8),end=dict(line=3,character=13)),selection
            update=request("textDocument/rename",at(3,10,newName="double_it"))["changes"]
            assert len(update[helper])==1 and len(update[uri])==3,update
            assert {r["range"]["start"]["line"]for r in update[uri]}=={1,3,8}
            changes=request("textDocument/rename",at(3,14,newName="item"))["changes"]
            assert len(changes[uri])==2 and set(r["range"]["start"]["line"] for r in changes[uri])=={2,3},changes
            alias=request("textDocument/rename",at(4,13,newName="local_pair"))["changes"]
            assert len(alias[uri])==2 and helper not in alias,alias
            request("textDocument/rename",at(3,14,newName="y"),error=-32602)
            request("textDocument/rename",at(3,14,newName="if"),error=-32602)
            request("unsupported",error=-32601)
            note("textDocument/didChange",dict(textDocument=dict(uri=uri,version=2),
                 contentChanges=[{"text":'print("🙂", missing)\n'}]))
            report=diagnostics(uri,"FPP1101")[0]
            assert report["range"]["start"]["line"]==0 and 11<=report["range"]["start"]["character"]<=19,report
            note("textDocument/didChange",dict(textDocument=dict(uri=uri,version=1),contentChanges=[{"text":source}]))
            assert symbol(0,15)is None
            note("textDocument/didChange",dict(textDocument=dict(uri=uri,version=3),contentChanges=[{"text":source}]))
            diagnostics(uri)
            # A genuine dependency must still be attributed to its module.
            note("textDocument/didChange",dict(textDocument=dict(uri=helper,version=2),
                 contentChanges=[{"text":helper_code.replace("x*2","unknown_name")}]))
            own=diagnostics(helper,"FPP1101")[0]
            assert not own["message"].startswith("Dependency") and own["range"]["start"]["line"]==1,own
            note("textDocument/didChange",dict(textDocument=dict(uri=uri,version=4),contentChanges=[{"text":source}]))
            remote=diagnostics(uri,"FPP1101")[0]
            assert remote["message"].startswith("Dependency helpers.fplus reports ") and remote["range"]["start"]==dict(line=0,character=0),remote
            note("textDocument/didChange",dict(textDocument=dict(uri=helper,version=3),contentChanges=[{"text":helper_code}]))
            diagnostics(helper)
            note("textDocument/didChange",dict(textDocument=dict(uri=uri,version=5),contentChanges=[{"text":source}]))
            diagnostics(uri)
            note("textDocument/didClose",dict(textDocument=dict(uri=uri)))
            diagnostics(uri)
            request("textDocument/hover",at(3,14),error=-32602)
            request("shutdown")
            note("exit")
            child.stdin.close()
            assert child.wait(timeout=10)==0
            assert not pending
        finally:
            if child.poll()is None:
                child.kill()
                child.wait()
            waiter.close()
        assert app.read_text()=="# unsaved editor text must never overwrite this file\n"
        assert lib.read_text()=="def stale(x):\n    return x\n"
    return seq

for r in range(int(sys.argv[1]) if len(sys.argv)>1 else 1):
    with TemporaryDirectory(prefix="F++ 測試 編輯器 ") as name:
        n=exercise(Path(name))
        print("PASS session",r+1,"requests",n,"full sync, JSON, aliases, UTF-16 and rename",flush=True)
print("lookup roundtrips",len(latencies),"median_ms",round(statistics.median(latencies),3),"max_ms",round(max(latencies),3))
