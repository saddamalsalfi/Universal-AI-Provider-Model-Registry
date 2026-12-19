import okhttp3.OkHttpClient
import okhttp3.Request
// Call from a background dispatcher. Inject a short-lived app session only.
fun models(session: String): String {
    val request=Request.Builder().url("https://portal.example/api/chat-models")
        .header("Authorization","Bearer $session").build()
    val client=OkHttpClient.Builder().followRedirects(false).build()
    return client.newCall(request).execute().use { require(it.isSuccessful); it.body.string() }
}
