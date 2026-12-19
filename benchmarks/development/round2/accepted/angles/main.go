package main
import ("os";"fmt";"bufio";"math")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    var xx,yy,xy,dist float64
    s:=bufio.NewScanner(f)
    for s.Scan(){
        var x,y float64
        if _,e:=fmt.Sscanf(s.Text(),"%f,%f",&x,&y);e!=nil{panic(e)}
        xx+=x*x;yy+=y*y;xy+=x*y
        dist+=(x-y)*(x-y)
    }
    fmt.Println(xy,xy/math.Sqrt(xx*yy),dist)
}
