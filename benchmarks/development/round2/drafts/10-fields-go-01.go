package main
import ("os";"fmt";"bufio";"strings")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    s:=bufio.NewScanner(f)
    total,empty,width:=0,0,0
    for s.Scan(){
        items:=strings.Split(s.Text(),"::")
        total+=len(items)
        width=max(width,len(items))
        for _,v:=range items{if v==""{empty++}}
    }
    if e:=s.Err();e!=nil{panic(e)}
    fmt.Println(total,empty,width)
}
