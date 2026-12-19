#!/usr/bin/env python3
"""Check independent loopback clients, body correctness and graceful shutdown."""
from pathlib import Path
import argparse,asyncio,csv,ssl,sys,tempfile,json,subprocess as sp
from verify import certificates,serve,driver,here

async def exercise(port,cert,n,rounds):
    ready=asyncio.Event()
    complete=asyncio.Event()
    arrived=0
    finished=0
    tls=ssl.create_default_context(cafile=str(cert))if cert else None
    async def run(index):
        nonlocal arrived,finished
        reader,writer=await asyncio.open_connection('127.0.0.1',port,ssl=tls,server_hostname="localhost"if tls else None)
        try:
            arrived+=1
            if arrived==n:ready.set()
            await ready.wait()
            for step in range(rounds):
                k=(index+step)%128
                writer.write(f"GET /items/{k} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
                await writer.drain()
                head=await reader.readuntil(b"\r\n\r\n")
                assert head.startswith(b"HTTP/1.1 200 OK\r\n")
                length=next(int(line.split(b":",1)[1])for line in head.split(b"\r\n")if line.lower().startswith(b'content-length:'))
                data=await reader.readexactly(length)
                assert json.loads(data)=={'id':str(k),'label':f'item-{k}' if k else '弦振動'}
            finished+=1
            if finished==n:complete.set()
            await complete.wait()
        finally:
            writer.close()
            try:await writer.wait_closed()
            except ConnectionError:pass
    await asyncio.wait_for(asyncio.gather(*(run(k)for k in range(n))),timeout=30)
    assert arrived==finished==n

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--executable",type=Path)
    parser.add_argument("--runs",type=int,default=10)
    parser.add_argument("--clients",type=int,default=256)
    arg=parser.parse_args()
    assert 1<=arg.clients<=512 and arg.runs>0
    with tempfile.TemporaryDirectory()as folder,arg.out.open('x')as f:
        d=Path(folder)
        exe=arg.executable or d/'server'
        if not arg.executable:sp.run([driver,'build',here/'main.fplus','--cpu','--services','-o',exe],check=True)
        identity=certificates(d,'loopback')
        writer=None
        for trial in range(arg.runs):
            for family in ['plain','tls']:
                ident=identity if family=='tls'else None
                with serve(exe,d,ident,limit=arg.clients,timeout=10000)as(port,log,stop):
                    asyncio.run(exercise(port,ident[0] if ident else None,arg.clients,8))
                assert log['served']==log['completed']==8*arg.clients and log['peak_clients']==arg.clients,log
                assert log['queued']==log['failed']==log['timeouts']==log['tls_failed']==0,log
                row={'trial':trial+1,'case':family,**log}
                if not writer:
                    writer=csv.DictWriter(f,fieldnames=list(row),lineterminator='\n');writer.writeheader()
                writer.writerow(row);f.flush()
                print('PASS',trial+1,family,arg.clients,'connections',log['served'],'validated',flush=True)
if __name__=='__main__':main()
