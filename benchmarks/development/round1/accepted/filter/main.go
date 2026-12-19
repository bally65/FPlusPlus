package main
import ("fmt";"os";"math")
func main(){
    f,err:=os.Open(os.Args[1])
    if err!=nil{panic(err)}
    defer f.Close()
    s,peak,total:=0.,0.,0.
    for{
        var x float64
        if _,err:=fmt.Fscan(f,&x);err!=nil{break}
        s=.75*s+.25*x
        peak=math.Max(peak,math.Abs(s))
        total+=s*s
    }
    fmt.Println(s,peak,total)
}
