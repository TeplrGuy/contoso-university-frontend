using Azure.Core;
using ContosoUniversity.WebApplication;
using System;
using System.Net;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

var credential = new FixtureCredential();
var receiver = new FixtureHandler();
using var client = new HttpClient(new BackendReadHandler(
    credential, new Uri("https://backend.invalid/prefix/"), "api://university/.default")
{
    InnerHandler = receiver
});
using (var request = new HttpRequestMessage(HttpMethod.Get, "https://backend.invalid/prefix/api/Students?page=2"))
using (var response = await client.SendAsync(request))
{
    if (response.StatusCode != HttpStatusCode.OK || receiver.Calls != 1
        || credential.Scope != "api://university/.default"
        || receiver.Authorization != "Bearer synthetic-test-token")
        throw new Exception("Read request did not carry the dedicated application token.");
}

foreach (var (method, address) in new[]
{
    (HttpMethod.Post, "https://backend.invalid/prefix/api/Students"),
    (HttpMethod.Put, "https://backend.invalid/prefix/api/Students/7"),
    (HttpMethod.Delete, "https://backend.invalid/prefix/api/Students/7"),
    (HttpMethod.Get, "https://other.invalid/prefix/api/Students"),
    (HttpMethod.Get, "https://backend.invalid/outside/api/Students"),
    (HttpMethod.Get, "http://backend.invalid/prefix/api/Students")
})
{
    using var request = new HttpRequestMessage(method, address);
    try
    {
        using var response = await client.SendAsync(request);
        throw new Exception("Unsafe request was not rejected.");
    }
    catch (InvalidOperationException) { }
}
if (receiver.Calls != 1 || credential.Calls != 1)
    throw new Exception("A rejected request acquired a token or reached the backend.");

credential.Fail = true;
try
{
    using var response = await client.GetAsync("https://backend.invalid/prefix/api/Students");
    throw new Exception("Credential failure was not propagated.");
}
catch (Azure.Identity.CredentialUnavailableException) { }
if (receiver.Calls != 1)
    throw new Exception("Credential failure sent an unauthenticated request.");
Console.WriteLine("PASS dedicated audience token, destination confinement, denied writes and fail-closed credential errors");

sealed class FixtureCredential : TokenCredential
{
    public string Scope { get; private set; }
    public int Calls { get; private set; }
    public bool Fail { get; set; }
    public override AccessToken GetToken(TokenRequestContext context, CancellationToken cancellationToken)
    {
        Calls++;
        if (Fail) throw new Azure.Identity.CredentialUnavailableException("Synthetic credential failure");
        if (context.Scopes.Length != 1) throw new Exception("Expected exactly one scope.");
        Scope = context.Scopes[0];
        return new AccessToken("synthetic-test-token", DateTimeOffset.UtcNow.AddMinutes(5));
    }
    public override ValueTask<AccessToken> GetTokenAsync(TokenRequestContext context, CancellationToken cancellationToken)
        => ValueTask.FromResult(GetToken(context, cancellationToken));
}

sealed class FixtureHandler : HttpMessageHandler
{
    public int Calls { get; private set; }
    public string Authorization { get; private set; }
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        Calls++;
        Authorization = request.Headers.Authorization?.ToString();
        return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK));
    }
}
