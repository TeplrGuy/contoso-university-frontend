using Azure.Core;
using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Threading;
using System.Threading.Tasks;

namespace ContosoUniversity.WebApplication;

public sealed class BackendReadHandler(TokenCredential credential, Uri address, string scope) : DelegatingHandler
{
    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        // Never send the application's identity to a redirect or caller-selected destination.
        if (request.RequestUri == null || !address.IsBaseOf(request.RequestUri)
            || request.RequestUri.Scheme != Uri.UriSchemeHttps)
        {
            throw new InvalidOperationException("The backend request must remain within the configured HTTPS API address.");
        }

        if (request.Method != HttpMethod.Get && request.Method != HttpMethod.Head)
        {
            throw new InvalidOperationException("The hosted frontend identity is read-only.");
        }

        var token = await credential.GetTokenAsync(new TokenRequestContext([scope]), cancellationToken);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token.Token);
        return await base.SendAsync(request, cancellationToken);
    }
}
