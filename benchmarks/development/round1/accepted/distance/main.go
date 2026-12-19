package main
import ("os";"fmt";"strings")
func main(){
    data,e:=os.ReadFile(os.Args[1])
    if e!=nil{panic(e)}
    lines:=strings.Split(string(data),"\n")
    x,y:=lines[0],lines[1]
    d:=make([]int,len(y)+1)
    for j:=range d{d[j]=j}
    for i:=range x{
        corner:=d[0]
        d[0]=i+1
        for j:=range y{
            cost:=0
            if x[i]!=y[j]{cost=1}
            corner,d[j+1]=d[j+1],min(corner+cost,d[j]+1,d[j+1]+1)
        }
    }
    fmt.Println(d[len(y)])
}
