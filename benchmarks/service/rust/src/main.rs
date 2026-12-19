// Rust Hyper baseline with Tokio's current-thread runtime.
use bytes::Bytes;
use http_body_util::Full;
use hyper::{Request, Response, Method, body::Incoming, server::conn::http1, service::service_fn};
use hyper_util::rt::{TokioIo, TokioTimer};
use std::{convert::Infallible, env, fs, time::Duration};
use tokio::net::TcpListener;

extern "C" {
    fn bench_init();
    fn bench_lookup(id: *const u8, length: i32, out: *mut u8) -> i32;
}

fn body(request: &Request<Incoming>) -> (u16, Bytes) {
    let fail=Bytes::from_static(br#"{"ok":false}"#);
    if request.method()!=Method::GET {return (405,fail)}
    let path=request.uri().path();
    if path=="/health"{return (200,Bytes::from_static(br#"{"ok":true}"#))}
    if let Some(id)=path.strip_prefix("/items/") {
        if id.is_empty() || id.len()>3 {return (404,fail)}
        if !id.bytes().all(|v|v.is_ascii_digit()) {return (400,fail)}
        let mut storage=[0_u8;256];
        // bench_lookup copies at most 255 bytes; the connection is confined
        // to this single-thread Tokio executor. No .await occurs in the call.
        let n=unsafe{bench_lookup(id.as_ptr(),id.len() as i32,storage.as_mut_ptr())};
        if n>=0 {
            return (200,Bytes::copy_from_slice(&storage[..n as usize]));
        }
    }
    (404,fail)
}
async fn serve(req:Request<Incoming>) -> Result<Response<Full<Bytes>>,Infallible> {
    let (code,payload)=body(&req);
    Ok(Response::builder().status(code).header("Content-Type","application/json")
        .body(Full::new(payload)).unwrap())
}
#[tokio::main(flavor="current_thread")]
async fn main(){
    unsafe{bench_init()};
    let listen=TcpListener::bind("127.0.0.1:0").await.unwrap();
    fs::write(env::args().nth(1).unwrap(),listen.local_addr().unwrap().port().to_string()).unwrap();
    loop {
        let (socket,_)=listen.accept().await.unwrap();
        socket.set_nodelay(true).unwrap();
        tokio::spawn(async move {
            let _=http1::Builder::new().timer(TokioTimer::new()).header_read_timeout(Duration::from_secs(15))
                .keep_alive(true).max_buf_size(8192).auto_date_header(false)
                .serve_connection(TokioIo::new(socket),service_fn(serve)).await;
        });
    }
}
