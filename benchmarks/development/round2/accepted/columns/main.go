package main
import ("os";"encoding/csv";"fmt";"math";"strconv")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    rows,e:=csv.NewReader(f).ReadAll()
    if e!=nil{panic(e)}
    sum,peak:=0.,0.
    for j:=range rows[0]{
        col:=make([]float64,len(rows))
        total:=0.
        for i,row:=range rows{
            v,e:=strconv.ParseFloat(row[j],64)
            if e!=nil{panic(e)}
            col[i]=v
            total+=v
        }
        mean:=total/float64(len(col))
        for _,v:=range col{
            d:=v-mean
            sum+=d*d
            peak=math.Max(peak,math.Abs(d))
        }
    }
    fmt.Println(sum,peak)
}
