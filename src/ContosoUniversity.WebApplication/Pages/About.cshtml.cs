using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Microsoft.Extensions.Logging;
using System;
using System.Net.Http;
using System.Threading.Tasks;

namespace ContosoUniversity.WebApplication.Pages
{
    public class AboutModel : PageModel
    {
        private readonly IHttpClientFactory client;
        private readonly ILogger<AboutModel> logger;

        public string Msg { get; set; }

        public AboutModel(IHttpClientFactory client, ILogger<AboutModel> logger)
        {
            this.client = client;
            this.logger = logger;
        }

        public async Task<IActionResult> OnGet()
        {
            HttpClient cli = client.CreateClient("client");
            try
            {
                var response = await cli.GetStringAsync("api/Values");
                Msg = response.ToString();
            }
            catch (Exception ex)
            {
                Msg = "University information is temporarily unavailable.";
                logger.LogWarning("Backend university information request failed ({ErrorType}).", ex.GetType().Name);
            }
            return Page();
        }
    }
}