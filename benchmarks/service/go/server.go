// Baseline using the standard HTTP/1.1 server and the same system SQLite.
package main

/*
#cgo LDFLAGS: -lsqlite3
#include "../lookup.c"
*/
import "C"
import (
	"fmt"
	"net"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"
	"unsafe"
)

var gate sync.Mutex

func get(w http.ResponseWriter, r *http.Request) {
	h := w.Header()
	h["Date"] = nil
	h.Set("Content-Type", "application/json")
	if r.Method != "GET" {
		w.WriteHeader(405)
		return
	}
	if r.URL.Path == "/health" {
		w.Write([]byte("{\"ok\":true}"))
		return
	}
	if strings.HasPrefix(r.URL.Path, "/items/") {
		id := r.URL.Path[7:]
		if len(id) == 0 || len(id) > 3 {
			w.WriteHeader(404)
			return
		}
		for _, v := range id {
			if v < '0' || v > '9' {
				w.WriteHeader(400)
				return
			}
		}
		var storage [256]byte
		gate.Lock()
		n := C.bench_lookup((*C.char)(unsafe.Pointer(unsafe.StringData(id))), C.int(len(id)), (*C.char)(unsafe.Pointer(&storage[0])))
		gate.Unlock()
		if n >= 0 {
			w.Write(storage[:n])
			return
		}
	}
	w.WriteHeader(404)
	w.Write([]byte("{\"ok\":false}"))
}
func main() {
	C.bench_init()
	l, e := net.Listen("tcp4", "127.0.0.1:0")
	if e != nil {
		panic(e)
	}
	server := &http.Server{Handler: http.HandlerFunc(get), ReadHeaderTimeout: 15 * time.Second,
		IdleTimeout: 15 * time.Second, WriteTimeout: 15 * time.Second, MaxHeaderBytes: 8192}
	if e = os.WriteFile(os.Args[1], []byte(fmt.Sprint(l.Addr().(*net.TCPAddr).Port)), 0600); e != nil {
		panic(e)
	}
	if e = server.Serve(l); e != nil {
		panic(e)
	}
}
