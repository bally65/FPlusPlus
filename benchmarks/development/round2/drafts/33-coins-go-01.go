package main
import ("os";"fmt")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    var d [61]int
    for i:=1;i<=60;i++{d[i]=99}
    for {
        var k int
        if _,e:=fmt.Fscan(f,&k);e!=nil{break}
        for i:=k;i<=60;i++{d[i]=min(d[i],d[i-k]+1)}
    }
    if d[60]>60{d[60]=-1}
    fmt.Println(d[60])
}
