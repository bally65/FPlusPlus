package main
import ("os";"fmt";"strings")
func main(){
    b,e:=os.ReadFile(os.Args[1])
    if e!=nil{panic(e)}
    words:=strings.Fields(string(b))
    f:=map[string]int{}
    for _,word:=range words{f[word]++}
    n,peak:=0,0
    for _,count:=range f{
        if count==1{n++}
        peak=max(count,peak)
    }
    fmt.Println(len(words),len(f),n,peak)
}
