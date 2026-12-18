from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path

admin.site.site_header = "ZAYORA. Fine Dining Admin"
admin.site.site_title = "ZAYORA. Portal"
admin.site.index_title = "ZAYORA Management — Build by Harish"


def robots_txt(_request):
    content = (
        "User-agent: *\n"
        "Disallow: /admin/\n"
        f"Disallow: /{settings.STAFF_PORTAL_PREFIX}\n"
        "Disallow: /checkout/\n"
        "Disallow: /cart/\n"
        "Disallow: /account/\n"
    )
    return HttpResponse(content, content_type="text/plain")


urlpatterns = [
    path("robots.txt", robots_txt, name="robots_txt"),
    path("admin/", admin.site.urls),
    path(settings.STAFF_PORTAL_PREFIX, include("dashboard.urls")),
    path("", include("restaurant.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
