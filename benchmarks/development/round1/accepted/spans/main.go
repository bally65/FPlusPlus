package main
import ("os";"fmt";"bufio")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    scan:=bufio.NewScanner(f)
    var low,high,n,total,peak int
    for scan.Scan(){
        var a,b int
        if _,e:=fmt.Sscanf(scan.Text(),"%d,%d",&a,&b);e!=nil{panic(e)}
        if n==0||a>high{
            n++
            total+=high-low
            peak=max(peak,high-low)
            low,high=a,b
        }else{high=max(high,b)}
    }
    fmt.Println(n,total+high-low,max(peak,high-low))
}
