package main
import ("os";"fmt";"bufio")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    var data [][2]float64
    var x,y,xx,xy float64
    s:=bufio.NewScanner(f)
    for s.Scan(){
        var a,b float64
        if _,e:=fmt.Sscanf(s.Text(),"%f,%f",&a,&b);e!=nil{panic(e)}
        data=append(data,[2]float64{a,b})
        x+=a;y+=b;xx+=a*a;xy+=a*b
    }
    n:=float64(len(data))
    slope:=(xy-x*y/n)/(xx-x*x/n)
    offset:=(y-slope*x)/n
    err:=0.0
    for _,p:=range data{d:=p[1]-slope*p[0]-offset;err+=d*d}
    fmt.Println(slope,offset,err)
}
