from django.urls import path
from . import views

app_name = 'xc_dahai'
urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    path('capabilities/', views.capability_market, name='capability_market'),
    path('flow/', views.flow_designer, name='flow_designer'),
    path('data/', views.data_catalog, name='data_catalog'),
    path('roles/', views.role_center, name='role_center'),
]