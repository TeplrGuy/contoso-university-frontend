using Azure.Core;
using Azure.Identity;
using ContosoUniversity.WebApplication;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using System;
using System.Net;
using System.Net.Http;
using System.Threading;

var builder = WebApplication.CreateBuilder(args);

builder.Services.Configure<CookiePolicyOptions>(options =>
{
    options.CheckConsentNeeded = context => true;
    options.MinimumSameSitePolicy = SameSiteMode.None;
});

var urlApi = builder.Configuration["URLAPI"];
var apiBaseUrl = builder.Configuration["Api:BaseUrl"];
var apiAddressSetting = urlApi ?? apiBaseUrl ?? builder.Configuration["Api:Address"];
if (!Uri.TryCreate(apiAddressSetting, UriKind.Absolute, out var apiAddress)
    || (apiAddress.Scheme != Uri.UriSchemeHttps && (apiAddress.Scheme != Uri.UriSchemeHttp || !apiAddress.IsLoopback))
    || apiAddress.UserInfo.Length != 0
    || apiAddress.Query.Length != 0
    || apiAddress.Fragment.Length != 0)
{
    var configurationKey = urlApi != null ? "URLAPI"
        : apiBaseUrl != null ? "Api:BaseUrl (Api__BaseUrl)" : "Api:Address (Api__Address)";
    throw new InvalidOperationException(
        $"{configurationKey} must be an absolute HTTPS URL (HTTP is allowed for loopback only), without user information, a query, or a fragment.");
}

var hostingMode = builder.Configuration["Hosting:Mode"];
var azureDev = string.Equals(hostingMode, "AzureDev", StringComparison.Ordinal);
if (hostingMode != null && !azureDev)
{
    throw new InvalidOperationException("Hosting:Mode must be AzureDev when configured.");
}
var apiScope = builder.Configuration["Api:Scope"];
if (azureDev && (!builder.Environment.IsEnvironment("AzureDev") || apiBaseUrl == null || urlApi != null
    || apiAddress.Scheme != Uri.UriSchemeHttps
    || !apiAddress.AbsolutePath.EndsWith("/", StringComparison.Ordinal)
    || string.IsNullOrWhiteSpace(apiScope)
    || !apiScope.StartsWith("api://", StringComparison.Ordinal)
    || !apiScope.EndsWith("/.default", StringComparison.Ordinal)
    || apiScope.Contains(' ') || apiScope.Contains('?') || apiScope.Contains('#')))
{
    throw new InvalidOperationException(
        "AzureDev requires environment AzureDev, explicit HTTPS Api:BaseUrl ending in '/', no URLAPI override, and a dedicated api:// API scope ending in /.default.");
}
// Unauthenticated fixtures are local-only; remote calls must opt into managed identity.
if (!azureDev && !apiAddress.IsLoopback)
{
    throw new InvalidOperationException("Remote backend access requires Hosting:Mode=AzureDev.");
}

var backendClient = builder.Services.AddHttpClient("client", client => client.BaseAddress = apiAddress)
    .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler
    {
        AllowAutoRedirect = false,
        UseCookies = false
    });
if (azureDev)
{
    builder.Services.AddSingleton<TokenCredential>(_ => new ManagedIdentityCredential(ManagedIdentityId.SystemAssigned));
    builder.Services.AddTransient<BackendReadHandler>(services =>
        new BackendReadHandler(services.GetRequiredService<TokenCredential>(), apiAddress, apiScope));
    backendClient.AddHttpMessageHandler<BackendReadHandler>();
}
builder.Services.AddHttpClient("readiness", client =>
{
    client.BaseAddress = apiAddress;
    client.Timeout = TimeSpan.FromSeconds(6);
}).ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler
{
    AllowAutoRedirect = false,
    UseCookies = false
});
builder.Services.AddRazorPages();
builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseExceptionHandler("/Error");
if (!app.Environment.IsDevelopment())
{
    app.UseHsts();
    app.UseHttpsRedirection();
}

app.UseStaticFiles();

app.UseRouting();
if (!app.Environment.IsDevelopment())
{
    app.Use(async (context, next) =>
    {
        var page = context.GetEndpoint()?.Metadata.GetMetadata<Microsoft.AspNetCore.Mvc.RazorPages.PageActionDescriptor>()?.ViewEnginePath;
        var mutationPage = page != null && (page.EndsWith("/Create", StringComparison.OrdinalIgnoreCase)
            || page.EndsWith("/Edit", StringComparison.OrdinalIgnoreCase)
            || page.EndsWith("/Delete", StringComparison.OrdinalIgnoreCase));
        if (mutationPage || (!HttpMethods.IsGet(context.Request.Method) && !HttpMethods.IsHead(context.Request.Method)))
        {
            context.Response.StatusCode = StatusCodes.Status403Forbidden;
            return;
        }
        await next(context);
    });
}
app.UseAuthorization();

app.MapHealthChecks("/health");
app.MapGet("/health/ready", async (IHttpClientFactory clients, HttpContext context) =>
{
    context.Response.Headers.CacheControl = "no-store";
    try
    {
        using var response = await clients.CreateClient("readiness").GetAsync(
            "health/ready", HttpCompletionOption.ResponseHeadersRead, context.RequestAborted);
        if (response.StatusCode == HttpStatusCode.OK)
        {
            return Results.Ok();
        }

        app.Logger.LogWarning("Backend readiness returned status {StatusCode}", (int)response.StatusCode);
        return Results.StatusCode(StatusCodes.Status503ServiceUnavailable);
    }
    catch (HttpRequestException)
    {
        app.Logger.LogWarning("Backend readiness request failed");
        return Results.StatusCode(StatusCodes.Status503ServiceUnavailable);
    }
    catch (OperationCanceledException) when (!context.RequestAborted.IsCancellationRequested)
    {
        app.Logger.LogWarning("Backend readiness request timed out");
        return Results.StatusCode(StatusCodes.Status503ServiceUnavailable);
    }
});

app.MapGet("/", () => Results.Redirect("/Index"));
app.MapRazorPages();

app.Run();
