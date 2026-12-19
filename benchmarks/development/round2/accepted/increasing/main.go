package main
import ("fmt";"os";"sort")
func main(){
    f,e:=os.Open(os.Args[1])
    if e!=nil{panic(e)}
    defer f.Close()
    tails:=[]int{}
    for{
        var x int
        if _,e:=fmt.Fscan(f,&x);e!=nil{break}
        i:=sort.SearchInts(tails,x)
        if i==len(tails){tails=append(tails,x)}else{tails[i]=x}
    }
    fmt.Println(len(tails))
}
