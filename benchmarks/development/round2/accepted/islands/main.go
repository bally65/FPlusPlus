package main
import ("os";"fmt";"encoding/csv")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    graph,e:=csv.NewReader(f).ReadAll()
    if e!=nil{panic(e)}
    seen:=make([]bool,len(graph))
    count,peak:=0,0
    for root:=range graph{
        if seen[root]{continue}
        seen[root]=true
        count++
        q:=[]int{root}
        for j:=0;j<len(q);j++{
            for v,edge:=range graph[q[j]]{
                if edge=="1" && !seen[v]{seen[v]=true;q=append(q,v)}
            }
        }
        peak=max(peak,len(q))
    }
    fmt.Println(count,peak)
}
