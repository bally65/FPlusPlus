#!/usr/bin/env python3
"""Loopback integration with fresh disposable certificates and optional local PostgreSQL."""
import argparse,csv,http.client,json,os,ssl,socket,subprocess as sp,tempfile,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

here=Path(__file__).resolve().parent
driver=here.parents[1]/'fpp'
def certificates(d,name):
    key=d/(name+'.key')
    cert=d/(name+'.crt')
    sp.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost',
            '-addext','subjectAltName=DNS:localhost','-keyout',key,'-out',cert],
           check=True,capture_output=True)
    key.chmod(0o600)
    return cert,key

@contextmanager
def serve(app,d,identity=None,limit=32,timeout=800,db=None,target=0):
    with tempfile.TemporaryDirectory(dir=d)as folder:
        portfile=Path(folder)/'ready'
        args=[app,portfile,str(target),str(limit),str(timeout),*(identity or ("",""))]
        if db:args.extend(['pg',*db])
        proc=sp.Popen(args,stdout=sp.PIPE,stderr=sp.PIPE,text=True)
        deadline=time.monotonic()+15
        stats={}
        try:
            while True:
                if proc.poll()!=None:raise RuntimeError(proc.communicate())
                if portfile.exists()and portfile.read_text().strip():break
                if time.monotonic()>deadline:raise RuntimeError("server startup timeout")
                time.sleep(.005)
            yield int(portfile.read_text()),stats,Path(str(portfile)+'.stop')
        finally:
            Path(str(portfile)+'.stop').touch()
            try:stdout,stderr=proc.communicate(timeout=10)
            except sp.TimeoutExpired:
                proc.kill();proc.wait()
                raise RuntimeError("server did not drain")
            if proc.returncode!=0:raise RuntimeError((proc.returncode,stdout,stderr[-800:]))
            stats.update(json.loads(stdout))

def query(port,cert=None):
    if cert:
        tls=ssl.create_default_context(cafile=str(cert))
        conn=http.client.HTTPSConnection("localhost",port,context=tls,timeout=5)
    else:
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
    try:
        for path,status,expected in [('/health',200,dict(ok=True)),('/items/0',200,dict(id="0",label="弦振動")),
             ('/items/83',200,dict(id='83',label='item-83')),('/items/155',404,dict(ok=False)),('/items/xyz',400,dict(ok=False))]:
            conn.request("GET",path)
            response=conn.getresponse()
            body=response.read()
            assert (response.status,json.loads(body))==(status,expected),(response.status,body)
            assert int(response.getheader("Content-Length"))==len(body)
    finally:conn.close()

def concurrent(port,cert,workers):
    with ThreadPoolExecutor(max_workers=workers)as pool:
        calls=[pool.submit(query,port,cert)for _ in range(workers)]
        for job in calls:job.result()

def client_check(exe,port,ca,host="localhost",reject=False):
    r=sp.run([exe,host,str(port),str(ca),str(int(reject))],capture_output=True,text=True,timeout=8)
    assert r.returncode==0 and ('rejected access denied' in r.stdout if reject else 'client-pass' in r.stdout),(r.stdout,r.stderr)

def basic(exe,client,d,identity,other,db):
    with serve(exe,d,identity,timeout=3000,db=db)as (port,log,stop):
        cert=identity[0] if identity else ''
        client_check(client,port,cert)
        if identity:
            client_check(client,port,other[0],reject=True)
            client_check(client,port,cert,host="127.0.0.1",reject=True)
        concurrent(port,cert or None,16)
    assert log['served']==81 and log['completed']==81 and log['failed']==0 and log['queued']==0,log
    if identity:assert log['tls_failed']>=2,log
    return log

def raw(port):
    return socket.create_connection(("127.0.0.1",port),timeout=4)

def edge_cases(exe,d):
    req=b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n"
    with serve(exe,d,limit=12,timeout=240)as (port,log,stop):
        with raw(port)as conn:
            conn.sendall(req[:7]);conn.sendall(req[7:]+req+req.replace(b"Host:",b"Connection: close\r\nHost:"))
            parts=[]
            while True:
                buf=conn.recv(2048)
                if not buf:break
                parts.append(buf)
            data=b"".join(parts)
            assert data.count(b'HTTP/1.1 200 OK')==3 and data.count(b'{"ok":true}')==3,data[:100]
        for test,status in [(b"GET /health HTTP/1.1\r\n\r\n",400),
                            (req.replace(b'Host:',b'Host: b\r\nHost:'),400),
                            (req.replace(b'Host:',b'Content-Length: 1\r\nHost:'),400),
                            (req.replace(b'Host:',b'Transfer-Encoding: chunked\r\nHost:'),400),
                            (req.replace(b'GET',b'POST'),405),
                            (req.replace(b'/health',b'/bad\xff'),400)]:
            with raw(port)as c:
                c.sendall(test)
                first=c.recv(256)
                assert first.startswith(f"HTTP/1.1 {status}".encode()),first
        with raw(port)as conn:
            conn.sendall(b"GET /"+b"A"*8187)
            assert conn.recv(1)==b""
        with raw(port)as idle:
            idle.sendall(b"GET /")
            query(port)
            assert idle.recv(1)==b""
        # Keep one reader stalled. Other connections must make progress and
        # the output queue must stay bounded even during shutdown.
        with raw(port)as stalled:
            stalled.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,1024)
            stalled.sendall(req.replace(b'/health',b'/payload')*1000)
            concurrent(port,None,8)
            time.sleep(.10)
            stop.touch()
            time.sleep(.48)
    assert log['timeouts']>=1 and log['oversize']==1,log
    assert log['peak_clients']<=12 and log['peak_buffered']<=12*16384 and log['queued']==0,log
    assert log['stalls']>0,log
    return log

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    ap.add_argument("--built",type=Path)
    ap.add_argument("--pg",nargs=2,metavar=("SOCKET_DIR","PORT"))
    ap.add_argument("--runs",type=int,default=1)
    ap.add_argument("--modes",nargs='+',default=['cpu'])
    opt=ap.parse_args()
    with tempfile.TemporaryDirectory()as tmp,opt.out.open("x")as stream:
        d=Path(tmp);identity=certificates(d,'server');other=certificates(d,'other')
        wr=None
        for mode in opt.modes:
            server,client=[(opt.built or d)/(label+'-'+mode)for label in ['main','client']]
            if not opt.built:
                for label,exe in [('main',server),('client',client)]:
                    sp.run([driver,"build",here/(label+'.fplus'),'--services','--'+mode,'-o',exe],check=True)
            for i in range(1,opt.runs+1):
                for family,cert in [('plain',None),('tls',identity),('limits',None)]:
                    log=edge_cases(server,d) if family=='limits' else basic(server,client,d,cert,other,opt.pg)
                    row={'mode':mode,'trial':i,'test':family,**log}
                    if not wr:
                        wr=csv.DictWriter(stream,fieldnames=list(row),lineterminator="\n");wr.writeheader()
                    wr.writerow(row);stream.flush()
                print(mode,i,"PASS",flush=True)

if __name__=='__main__':main()
