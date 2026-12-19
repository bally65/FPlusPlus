package main
import ("fmt";"os";"encoding/csv";"strconv")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    rows,e:=csv.NewReader(f).ReadAll()
    if e!=nil{panic(e)}
    d:=make([]int,len(rows))
    for i:=1;i<len(d);i++{d[i]=10000}
    for range rows{
        for i,row:=range rows{
            for j,s:=range row{
                w,e:=strconv.Atoi(s)
                if e!=nil{panic(e)}
                if w>=0{d[j]=min(d[j],d[i]+w)}
            }
        }
    }
    n,sum,high:=0,0,0
    for _,v:=range d{
        if v<10000{n++;sum+=v;high=max(high,v)}
    }
    fmt.Println(n,sum,high)
}
