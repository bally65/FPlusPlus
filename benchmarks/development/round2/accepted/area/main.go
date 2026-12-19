package main
import ("os";"fmt";"math";"bufio")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    var start,prev,last,total,absolute float64
    s:=bufio.NewScanner(f)
    for i:=0;s.Scan();i++{
        var t,x float64
        if _,e:=fmt.Sscanf(s.Text(),"%f,%f",&t,&x);e!=nil{panic(e)}
        if i==0{start=t}else{
            a:=(x+last)*(t-prev)/2
            total+=a
            absolute+=math.Abs(a)
        }
        prev,last=t,x
    }
    fmt.Println(total,total/(prev-start),absolute)
}
