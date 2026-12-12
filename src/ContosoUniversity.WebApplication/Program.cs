using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using System;

var builder = WebApplication.CreateBuilder(args);

builder.Services.Configure<CookiePolicyOptions>(options =>
{
    options.CheckConsentNeeded = context => true;
    options.MinimumSameSitePolicy = SameSiteMode.None;
});

var urlApi = builder.Configuration["URLAPI"];
var apiAddressSetting = urlApi ?? builder.Configuration["Api:Address"];
if (!Uri.TryCreate(apiAddressSetting, UriKind.Absolute, out var apiAddress)
    || (apiAddress.Scheme != Uri.UriSchemeHttps && (apiAddress.Scheme != Uri.UriSchemeHttp || !apiAddress.IsLoopback))
    || apiAddress.UserInfo.Length != 0
    || apiAddress.Query.Length != 0
    || apiAddress.Fragment.Length != 0)
{
    var configurationKey = urlApi != null ? "URLAPI" : "Api:Address (Api__Address)";
    throw new InvalidOperationException(
        $"{configurationKey} must be an absolute HTTPS URL (HTTP is allowed for loopback only), without user information, a query, or a fragment.");
}

builder.Services.AddHttpClient("client", client => client.BaseAddress = apiAddress);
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
app.UseAuthorization();

app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Redirect("/Index"));
app.MapRazorPages();

app.Run();
