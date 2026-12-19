// Package uaireg connects trusted servers to the private runtime API.
package uaireg

import (
 "bytes"
 "context"
 "encoding/json"
 "fmt"
 "net/http"
 "net/url"
 "os"
 "strings"
 "time"
)
func request(ctx context.Context, method, path string, data any) (json.RawMessage,error) {
 base,err:=url.Parse(strings.TrimRight(os.Getenv("UAIREG_URL"),"/"))
 if err!=nil || base.Host=="" || base.User!=nil || base.RawQuery!="" || base.Fragment!="" || !(base.Scheme=="https" || (base.Scheme=="http" && (base.Hostname()=="localhost" || base.Hostname()=="127.0.0.1"))) {
 return nil,fmt.Errorf("invalid gateway")
 }
 var body []byte
 if data!=nil { body,err=json.Marshal(data); if err!=nil{return nil,err} }
 req,err:=http.NewRequestWithContext(ctx,method,base.String()+"/v1/runtime/"+path,bytes.NewReader(body))
 if err!=nil {return nil,err}
 req.Header.Set("Authorization","Bearer "+os.Getenv("UAIREG_API_KEY"))
 req.Header.Set("Content-Type","application/json")
 cl:=http.Client{Timeout:65*time.Second,CheckRedirect:func(*http.Request,[]*http.Request) error{return http.ErrUseLastResponse}}
 res,err:=cl.Do(req);if err!=nil{return nil,err}
 defer res.Body.Close()
 if res.StatusCode!=200 {return nil,fmt.Errorf("HTTP %d",res.StatusCode)}
 var result json.RawMessage
 err=json.NewDecoder(res.Body).Decode(&result)
 return result,err
}
func Models(ctx context.Context)(json.RawMessage,error){
 return request(ctx,"GET","models?channel=chat&app="+url.QueryEscape(os.Getenv("UAIREG_APP_ID")),nil)
}
func Chat(ctx context.Context,text string)(json.RawMessage,error){
 return request(ctx,"POST","chat",map[string]string{"app":os.Getenv("UAIREG_APP_ID"),"channel":"chat","text":text})
}
