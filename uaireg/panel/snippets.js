// Generate server examples from validated application and model IDs. Never interpolate a key.
export const formats = [
  "cURL",
  "Python",
  "Node.js",
  "PHP",
  "PowerShell",
  "C#",
  "Java",
  "Go",
];
export function requestFor(id, op, target, openai = false, channel = "chat") {
  const list = op === "models",
    emb = op === "embeddings";
  const path = openai
    ? list
      ? "models"
      : emb
        ? "embeddings"
        : "chat/completions"
    : list
      ? "runtime/models?app=" + encodeURIComponent(id) + "&channel=" + channel
      : emb
        ? "runtime/invoke"
        : "runtime/chat";
  const body = list
    ? null
    : openai
      ? {
          model: target || "default",
          ...(emb
            ? { input: "Hello" }
            : { messages: [{ role: "user", content: "Hello" }] }),
        }
      : {
          app: id,
          channel: emb ? "system" : channel,
          operation: emb ? "embeddings" : "chat",
          text: "Hello",
          ...(target ? { target_id: target } : {}),
        };
  return { path: "/v1/" + path, body, method: list ? "GET" : "POST" };
}
export function snippet(format, { path, body, method }) {
  const data = JSON.stringify(body);
  const payload = body ? JSON.stringify(data) : "";
  const url = '"$UAIREG_URL' + path + '"';
  switch (format) {
    case "cURL":
      return `curl --fail-with-body ${url} \\
  -H "Authorization: Bearer $UAIREG_API_KEY"${
    body
      ? ` \\
  -H "Content-Type: application/json" \\
  -d '${data}'`
      : ""
  }`;
    case "Python":
      return `import os, httpx

res = httpx.request(
    "${method}", os.environ["UAIREG_URL"] + "${path}",
    headers={"Authorization": "Bearer " + os.environ["UAIREG_API_KEY"]},${
      body
        ? `
    json=${data},`
        : ""
    }
    timeout=65, follow_redirects=False, trust_env=False,
)
res.raise_for_status()
print(res.json())`;
    case "Node.js":
      return `const res = await fetch(process.env.UAIREG_URL + "${path}", {
  method: "${method}", redirect: "error",
  headers: {
    "Authorization": "Bearer " + process.env.UAIREG_API_KEY,
    "Content-Type": "application/json"
  },${
    body
      ? `
  body: JSON.stringify(${data}),`
      : ""
  }
  signal: AbortSignal.timeout(65000)
});
if (!res.ok) throw Error("HTTP " + res.status);
console.log(await res.json());`;
    case "PHP":
      return `<?php
$ch = curl_init(getenv('UAIREG_URL').'${path}');
curl_setopt_array($ch, [
    CURLOPT_HTTPHEADER => [
        'Authorization: Bearer '.getenv('UAIREG_API_KEY'),
        'Content-Type: application/json'
    ],
    CURLOPT_FOLLOWLOCATION => false,
    CURLOPT_TIMEOUT => 65,${
      body
        ? `
    CURLOPT_POSTFIELDS => '${data}',`
        : ""
    }
    CURLOPT_RETURNTRANSFER => true
]);
$out = curl_exec($ch);
if ($out === false || curl_getinfo($ch, CURLINFO_HTTP_CODE) !== 200)
    throw new RuntimeException('Gateway error');
echo $out;`;
    case "PowerShell":
      return `$params = @{
  Uri = "$env:UAIREG_URL${path}"
  Headers = @{ Authorization = "Bearer $env:UAIREG_API_KEY" }
  Method = '${method}'
  MaximumRedirection = 0${
    body
      ? `
  ContentType = 'application/json'
  Body = '${data}'`
      : ""
  }
}
Invoke-RestMethod @params`;
    case "C#":
      return `using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using var http = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false });
http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue(
    "Bearer", Environment.GetEnvironmentVariable("UAIREG_API_KEY"));
var uri = Environment.GetEnvironmentVariable("UAIREG_URL") + "${path}";
using var res = await http.${
        body
          ? `PostAsync(uri,
    new StringContent(${payload}, Encoding.UTF8, "application/json"))`
          : "GetAsync(uri)"
      };
res.EnsureSuccessStatusCode();
Console.WriteLine(await res.Content.ReadAsStringAsync());`;
    case "Java":
      return `import java.net.URI;
import java.net.http.*;
public class Example {
  public static void main(String[] args) throws Exception {
    var req = HttpRequest.newBuilder(URI.create(System.getenv("UAIREG_URL") + "${path}"))
      .header("Authorization", "Bearer " + System.getenv("UAIREG_API_KEY"))
      .header("Content-Type", "application/json")
      .${body ? `POST(HttpRequest.BodyPublishers.ofString(${payload}))` : "GET()"}.build();
    var res = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString());
    if(res.statusCode()!=200) throw new Exception("Gateway error");
    System.out.println(res.body());
  }
}`;
    case "Go":
      return `package main
import ("net/http"; "os"; "io"; "time"${body ? '; "strings"' : ""})
func main() {
  client := http.Client{Timeout:65*time.Second,CheckRedirect:func(*http.Request,[]*http.Request)error{return http.ErrUseLastResponse}}
  req, err := http.NewRequest("${method}", os.Getenv("UAIREG_URL")+"${path}", ${body ? `strings.NewReader(${payload})` : "nil"})
  if err != nil {panic(err)}
  req.Header.Set("Authorization","Bearer "+os.Getenv("UAIREG_API_KEY"))
  req.Header.Set("Content-Type","application/json")
  res,err := client.Do(req)
  if err != nil {panic(err)}
  defer res.Body.Close()
  if res.StatusCode!=200 {panic(res.Status)}
  io.Copy(os.Stdout,res.Body)
}`;
  }
}
