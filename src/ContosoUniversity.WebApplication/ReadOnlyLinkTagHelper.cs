using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Razor.TagHelpers;
using Microsoft.Extensions.Hosting;
using System;

namespace ContosoUniversity.WebApplication;

[HtmlTargetElement("a", Attributes = "asp-page")]
public sealed class ReadOnlyLinkTagHelper(IWebHostEnvironment environment) : TagHelper
{
    [HtmlAttributeName("asp-page")]
    public string Page { get; set; }

    public override int Order => int.MaxValue;

    public override void Process(TagHelperContext context, TagHelperOutput output)
    {
        var action = Page?.Split('/')[^1];
        if (!environment.IsDevelopment()
            && (string.Equals(action, "Create", StringComparison.OrdinalIgnoreCase)
                || string.Equals(action, "Edit", StringComparison.OrdinalIgnoreCase)
                || string.Equals(action, "Delete", StringComparison.OrdinalIgnoreCase)))
        {
            output.SuppressOutput();
        }
    }
}
