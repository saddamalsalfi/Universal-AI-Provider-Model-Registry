using Microsoft.Extensions.DependencyInjection;
using Uaireg;

public static class UairegServices
{
    public static IServiceCollection AddUaireg(this IServiceCollection services)
    {
        return services.AddSingleton<Client>(_ => new Client(
            new Uri(Environment.GetEnvironmentVariable("UAIREG_URL")!),
            Environment.GetEnvironmentVariable("UAIREG_API_KEY")!));
    }
}
