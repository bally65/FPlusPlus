package main
import ("os";"fmt";"strings";"bufio";"unicode/utf8")
func main() {
    f,err:=os.Open(os.Args[1])
    if err!=nil{panic(err)}
    defer f.Close()
    n,width,first:=0,0,-1
    s:=bufio.NewScanner(f)
    for i:=0;s.Scan();i++{
        t:=s.Text()
        if strings.HasPrefix(t,"ERROR "){
            if n==0{first=i}
            n++
            width=max(width,utf8.RuneCountInString(t))
        }
    }
    if err:=s.Err();err!=nil{panic(err)}
    fmt.Println(n,width,first)
}
