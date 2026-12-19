package main
import ("os";"fmt";"encoding/csv";"strconv")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    rows,e:=csv.NewReader(f).ReadAll()
    if e!=nil{panic(e)}
    a:=make([][]float64,len(rows))
    for i,row:=range rows{
        for _,field:=range row{
            v,e:=strconv.ParseFloat(field,64)
            if e!=nil{panic(e)}
            a[i]=append(a[i],v)
        }
    }
    sum,peak,count:=0.,0.,0
    for i:=1;i<len(a)-1;i++{
        for j:=1;j<len(a[i])-1;j++{
            dx:=a[i][j+1]-a[i][j-1]
            dy:=a[i+1][j]-a[i-1][j]
            g:=dx*dx+dy*dy
            sum+=g
            if g>peak{peak=g}
            if g>100{count++}
        }
    }
    fmt.Println(sum,peak,count)
}
