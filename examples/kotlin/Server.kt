import io.uaireg.Client
import java.net.URI
fun main(){
    val client=Client(URI.create(System.getenv("UAIREG_URL")),System.getenv("UAIREG_TOKEN"))
    println(client.models("portal","chat"))
}
