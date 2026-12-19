package main
import ("os";"fmt";"encoding/json")
func main(){
    data,err:=os.ReadFile(os.Args[1])
    if err!=nil{panic(err)}
    var d struct{Products []struct{Price int;Quantity *int}}
    if err:=json.Unmarshal(data,&d);err!=nil{panic(err)}
    missing,total:=0,0
    for _,p:=range d.Products{
        q:=1
        if p.Quantity==nil{missing++}else{q=*p.Quantity}
        total+=p.Price*q
    }
    fmt.Println(len(d.Products),missing,total)
}
