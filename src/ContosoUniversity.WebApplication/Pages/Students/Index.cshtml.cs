using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using Newtonsoft.Json;
using System.Net.Http;
using System.Threading.Tasks;

namespace ContosoUniversity.WebApplication.Pages.Students
{
    public class IndexModel : PageModel
    {
        private readonly IHttpClientFactory client;

        public string CurrentFilter { get; set; }

        public IndexModel(IHttpClientFactory client)
        {
            this.client = client;
        }

        public Models.APIViewModels.StudentResult Student { get; set; }

        public async Task<IActionResult> OnGetAsync(int? id, string SearchString, int? PageNumber)
        {
            if (string.IsNullOrEmpty(SearchString))
            {
                var response = await client.CreateClient("client").GetStringAsync("api/Students?page=" + (PageNumber ?? 1).ToString());
                Student = JsonConvert.DeserializeObject<Models.APIViewModels.StudentResult>(response);
            }
            else
            {
                var response = await client.CreateClient("client").GetStringAsync("api/Students/Search?name=" + SearchString);
                Student = JsonConvert.DeserializeObject<Models.APIViewModels.StudentResult>(response);
            }

            return Page();
        }
    }
}