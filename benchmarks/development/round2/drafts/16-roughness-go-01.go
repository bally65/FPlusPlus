package main
import ("os";"fmt";"math")
func main(){
    f,err:=os.Open(os.Args[1])
    if err!=nil{panic(err)}
    defer f.Close()
    var a,b,c,total,squares,peak float64
    if _,err:=fmt.Fscan(f,&a,&b);err!=nil{panic(err)}
    for {
        if _,err:=fmt.Fscan(f,&c);err!=nil{break}
        d:=math.Abs(a-2*b+c)
        total+=d
        squares+=d*d
        peak=math.Max(peak,d)
        a,b=b,c
    }
    fmt.Println(total,squares,peak)
}
