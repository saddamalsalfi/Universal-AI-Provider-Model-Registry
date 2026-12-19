package main
import ("encoding/json"; "fmt"; "net/http"; "os"; "time")
func main(){
 client:=http.Client{Timeout:15*time.Second,CheckRedirect:func(*http.Request,[]*http.Request)error{return http.ErrUseLastResponse}}
 req,err:=http.NewRequest("GET","https://registry.example/v1/runtime/models?app=portal&channel=chat",nil)
 if err!=nil{panic(err)}
 req.Header.Set("Authorization","Bearer "+os.Getenv("UAIREG_TOKEN"))
 reply,err:=client.Do(req)
 if err!=nil{panic(err)}
 defer reply.Body.Close()
 if reply.StatusCode!=200{panic("Unavailable")}
 var models []struct{Model string}
 if err:=json.NewDecoder(reply.Body).Decode(&models); err!=nil{panic(err)}
 for _,v:=range models{fmt.Println(v.Model)}
}
