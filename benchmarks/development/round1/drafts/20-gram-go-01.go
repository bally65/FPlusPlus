package main
import ("fmt";"os";"encoding/csv";"strconv";"math")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    rows,e:=csv.NewReader(f).ReadAll()
    if e!=nil{panic(e)}
    cols:=make([][]float64,len(rows[0]))
    for _,row:=range rows{
        for j,field:=range row{
            x,e:=strconv.ParseFloat(field,64)
            if e!=nil{panic(e)}
            cols[j]=append(cols[j],x)
        }
    }
    trace,sum,off:=0.,0.,0.
    for i,a:=range cols{
        for j,b:=range cols{
            g:=0.
            for k,x:=range a{g+=x*b[k]}
            sum+=g*g
            if i==j{trace+=g}else{off=math.Max(off,math.Abs(g))}
        }
    }
    fmt.Println(trace,sum,off)
}
