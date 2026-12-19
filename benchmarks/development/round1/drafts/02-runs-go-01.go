package main
import ("fmt"; "os")
func main() {
    f,err:=os.Open(os.Args[1])
    if err!=nil { panic(err) }
    defer f.Close()
    count,length,best,start:=0,0,0,-1
    for i:=0;;i++ {
        var x int
        if _,err:=fmt.Fscan(f,&x);err!=nil {break}
        if x<=10 {length=0;continue}
        if length==0 {count++}
        length++
        if length>best {best=length;start=i+1-length}
    }
    fmt.Println(count,best,start)
}
