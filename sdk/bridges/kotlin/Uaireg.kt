package io.uaireg
import java.net.URI

class Uaireg {
    private val client = Client(URI.create(System.getenv("UAIREG_URL")), System.getenv("UAIREG_API_KEY"))
    fun models(): String = client.models(System.getenv("UAIREG_APP_ID"), "chat")
    fun invoke(jsonBody: String): String = client.invoke(jsonBody)
}
