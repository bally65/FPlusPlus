package main
import ("encoding/json";"fmt";"os")
func main(){
    b,e:=os.ReadFile(os.Args[1])
    if e!=nil{panic(e)}
    var doc struct { Items []struct{ Active bool; N int } }
    if err:=json.Unmarshal(b,&doc);err!=nil{panic(err)}
    n,sum,best:=0,0,0
    for _,item:=range doc.Items{
        if item.Active{
            if n==0||item.N>best{best=item.N}
            n++
            sum+=item.N
        }
    }
    fmt.Println(n,sum,best)
}
