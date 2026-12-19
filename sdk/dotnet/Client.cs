using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Uaireg;
public sealed class Client : IDisposable
{
    private readonly HttpClient http;
    public Client(Uri service, string token)
    {
        if (!(service.Scheme == "https" || service.Scheme == "http" && service.IsLoopback)
            || service.UserInfo.Length > 0 || service.Query.Length > 0 || service.Fragment.Length > 0)
            throw new ArgumentException("INVALID_ENDPOINT");
        http = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false })
        {
            BaseAddress = new Uri(service.AbsoluteUri.TrimEnd('/') + "/v1/"),
            Timeout = TimeSpan.FromSeconds(65)
        };
        http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
    }
    public async Task<RuntimeModel[]> ModelsAsync(string app, string channel, CancellationToken ct = default)
    {
        if (!Regex.IsMatch(app, "^[A-Za-z0-9_.-]+$") || channel is not ("system" or "chat"))
            throw new ArgumentException("INVALID_INPUT");
        return await http.GetFromJsonAsync<RuntimeModel[]>($"runtime/models?app={app}&channel={channel}", ct) ?? [];
    }
    public async Task<JsonElement> InvokeAsync(string app, string channel, string operation, string text,
        string? target_id = null, CancellationToken ct = default)
    {
        using var reply = await http.PostAsJsonAsync("runtime/invoke",new {app, channel, operation, text, target_id},ct);
        reply.EnsureSuccessStatusCode();
        return await reply.Content.ReadFromJsonAsync<JsonElement>(ct);
    }
    public void Dispose() => http.Dispose();
}
