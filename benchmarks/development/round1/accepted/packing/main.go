package main
import ("fmt";"os";"bufio")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    scan:=bufio.NewScanner(f)
    var dp [38]int
    for scan.Scan(){
        var w,v int
        if _,e:=fmt.Sscanf(scan.Text(),"%d,%d",&w,&v);e!=nil{panic(e)}
        for j:=37;j>=w;j--{dp[j]=max(dp[j],dp[j-w]+v)}
    }
    fmt.Println(dp[37])
}
