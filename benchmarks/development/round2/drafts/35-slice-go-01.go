package main
import ("os";"fmt")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    best,current:=-101,0
    for{
        var x int
        if _,e:=fmt.Fscan(f,&x);e!=nil{break}
        current=max(x,current+x)
        best=max(best,current)
    }
    fmt.Println(best)
}
