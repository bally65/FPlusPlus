package main
import ("os";"fmt")
func main(){
    data,e:=os.ReadFile(os.Args[1])
    if e!=nil{panic(e)}
    depth,highest,valid:=0,0,1
    quoted,escape:=false,false
    for _,c:=range data{
        if escape{escape=false;continue}
        if c=='"'{quoted=!quoted;continue}
        if quoted{escape=c=='\\';continue}
        if c=='('{depth++}
        if c==')'{depth--}
        if depth<0{valid=0}
        if depth>highest{highest=depth}
    }
    if depth!=0{valid=0}
    fmt.Println(valid,highest,depth)
}
