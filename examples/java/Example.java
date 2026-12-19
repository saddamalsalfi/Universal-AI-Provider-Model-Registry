import io.uaireg.Client;
import java.net.URI;
public class Example {
    public static void main(String[] args) throws Exception {
        var client = new Client(URI.create(System.getenv("UAIREG_URL")), System.getenv("UAIREG_TOKEN"));
        System.out.println(client.models("portal","chat"));
    }
}
