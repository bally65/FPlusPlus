package main
import ("os"; "fmt"; "bufio"; "unicode/utf8")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil {panic(e)}
    defer f.Close()
    s:=bufio.NewScanner(f)
    counts:=map[string]int{}
    var labels []string
    for s.Scan(){key:=s.Text();labels=append(labels,key);counts[key]++}
    if e:=s.Err();e!=nil {panic(e)}
    best,index:=0,0
    for i,key:=range labels{
        if counts[key]>best{best=counts[key];index=i}
    }
    fmt.Println(len(counts),best,index,utf8.RuneCountInString(labels[index]))
}
