// Closed-loop load generator for the local fixture only. One in-flight request
// per connection. Every response is parsed and compared to its expected body.
package main

import (
	"bufio"
	"bytes"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"os"
	"sort"
	"strconv"
	"sync"
	"time"
)

type Fixture struct{ req, want []byte }
type Result struct {
	Clients, Requests, Failures int
	RPS, P50, P99, P999, Worst  float64
}

func integer(index, low, high int) int {
	v, err := strconv.Atoi(os.Args[index])
	if err != nil || v < low || v > high {
		panic("invalid fixture argument")
	}
	return v
}
func main() {
	port, n, k := integer(1, 1024, 65535), integer(2, 1, 128), integer(3, 1, 32768)
	if n*k > 131072 {
		panic("fixture limit")
	}
	var cases []Fixture
	for i := 0; i < 128; i++ {
		path, label, want := "/health", fmt.Sprintf("item-%d", i), "{\"ok\":true}"
		if os.Args[4] == "query" {
			if i == 0 {
				label = "弦振動"
			}
			path = fmt.Sprintf("/items/%d", i)
			want = fmt.Sprintf("{\"id\":\"%d\",\"label\":\"%s\"}", i, label)
		}
		req := "GET " + path + " HTTP/1.1\r\nHost: localhost\r\n\r\n"
		cases = append(cases, Fixture{[]byte(req), []byte(want)})
	}
	ns := make([]int64, n*k)
	var ready, running sync.WaitGroup
	ready.Add(n)
	running.Add(n)
	goNow := make(chan struct{})
	failures := make([]int, n)
	for j := 0; j < n; j++ {
		go func(id int) {
			defer running.Done()
			socket, e := net.DialTimeout("tcp4", fmt.Sprintf("127.0.0.1:%d", port), 3*time.Second)
			if e != nil {
				panic(e)
			}
			defer socket.Close()
			socket.SetDeadline(time.Now().Add(30 * time.Second))
			in := bufio.NewReaderSize(socket, 4096)
			buffer := make([]byte, 4096)
			serve := func(i int) bool {
				f := cases[(i+id*23)%len(cases)]
				sent, err := socket.Write(f.req)
				if err != nil || sent != len(f.req) {
					return false
				}
				h, e := in.ReadSlice('\n')
				if e != nil || !bytes.Equal(h, []byte("HTTP/1.1 200 OK\r\n")) {
					return false
				}
				length := -1
				for {
					h, e = in.ReadSlice('\n')
					if e != nil {
						return false
					}
					if len(h) == 2 && h[0] == '\r' {
						break
					}
					if len(h) > 15 && bytes.EqualFold(h[:15], []byte("Content-Length:")) {
						length, e = strconv.Atoi(string(bytes.TrimSpace(h[15:])))
						if e != nil {
							return false
						}
					}
				}
				if length != len(f.want) || length > len(buffer) {
					return false
				}
				_, e = io.ReadFull(in, buffer[:length])
				return e == nil && bytes.Equal(f.want, buffer[:length])
			}
			for i := 0; i < 24; i++ {
				if !serve(i) {
					panic("warmup validation failed")
				}
			}
			ready.Done()
			<-goNow
			for i := 0; i < k; i++ {
				start := time.Now()
				if !serve(i) {
					failures[id] = k - i
					return
				}
				ns[id*k+i] = time.Since(start).Nanoseconds()
			}
		}(j)
	}
	ready.Wait()
	start := time.Now()
	close(goNow)
	running.Wait()
	sec := time.Since(start).Seconds()
	bad := 0
	for _, f := range failures {
		bad += f
	}
	if len(os.Args) > 5 {
		f, err := os.Create(os.Args[5])
		if err != nil {
			panic(err)
		}
		if binary.Write(f, binary.LittleEndian, ns) != nil {
			panic("cannot save samples")
		}
		f.Close()
	}
	sort.Slice(ns, func(i, j int) bool { return ns[i] < ns[j] })
	quant := func(numerator int) float64 { return float64(ns[(len(ns)*numerator+999)/1000-1]) / 1000 }
	json.NewEncoder(os.Stdout).Encode(Result{n, k * n, bad, float64(k*n-bad) / sec, quant(500), quant(990), quant(999), quant(1000)})
	if bad != 0 {
		os.Exit(1)
	}
}
