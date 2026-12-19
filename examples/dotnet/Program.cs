using Uaireg;
using System.Text.Json;
using var client = new Client(new Uri(Environment.GetEnvironmentVariable("UAIREG_URL")!), Environment.GetEnvironmentVariable("UAIREG_TOKEN")!);
Console.WriteLine(JsonSerializer.Serialize(await client.ModelsAsync("portal", "chat")));
