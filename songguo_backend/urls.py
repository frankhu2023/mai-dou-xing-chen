from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from django.conf.urls.static import static
from django.conf import settings

urlpatterns = [
    path('admin/', admin.site.urls),
    path('gis/', include('gis_app.urls')),  # 所有 gis_app 的 URL 都以 /gis/ 开头
    # 根路径重定向到 /gis/map/
    #path('', RedirectView.as_view(url='/gis/map/', permanent=False)),
    path('', include('gis_app.urls')),
    path('xc_dahai/', include('xc_dahai.urls')),
    path('yusuan/', include('yusuan_tuzhi.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
