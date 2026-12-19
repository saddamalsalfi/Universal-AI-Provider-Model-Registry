package io.uaireg;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.io.IOException;
import java.util.Set;

/** Java 17+, including Kotlin/JVM. Returns UTF-8 JSON for the host's existing codec. */
public final class Client {
    private final HttpClient http = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER).connectTimeout(Duration.ofSeconds(5)).build();
    private final String token;
    private final String base;
    public Client(URI service, String token) {
        if (service.getHost() == null || service.getUserInfo()!=null || service.getQuery()!=null
          || service.getFragment()!=null || !("https".equals(service.getScheme()) ||
            "http".equals(service.getScheme()) && Set.of("localhost","127.0.0.1").contains(service.getHost())))
            throw new IllegalArgumentException("INVALID_ENDPOINT");
        this.base=service.toString().replaceAll("/+$","")+"/v1/";
        this.token=token;
    }
    private String send(String path, String body) throws IOException, InterruptedException {
        var builder=HttpRequest.newBuilder(URI.create(base+path))
            .timeout(Duration.ofSeconds(65)).header("Authorization","Bearer "+token);
        if (body!=null) builder.header("Content-Type","application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body));
        var res=http.send(builder.build(),HttpResponse.BodyHandlers.ofString());
        if (res.statusCode()/100!=2) throw new IOException("HTTP_"+res.statusCode());
        return res.body();
    }
    public String models(String app,String channel) throws IOException,InterruptedException {
        if (!app.matches("[a-zA-Z0-9_.-]+") || !Set.of("chat","system").contains(channel))
            throw new IllegalArgumentException("INVALID_INPUT");
        return send("runtime/models?app="+app+"&channel="+channel,null);
    }
    public String invoke(String serializedBody) throws IOException,InterruptedException {
        return send("runtime/invoke",serializedBody);
    }
}
