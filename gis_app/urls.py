from django.urls import path
from . import views
from . import agent_views

urlpatterns = [
    path('api/province.geojson', views.province_geojson, name='province_geojson'),
    path('api/citystate.geojson', views.citystate_geojson, name='citystate_geojson'),
    path('api/cell.geojson', views.cell_geojson, name='cell_geojson'),
    path('map/', views.map_view, name='map_view'),
    path('api/city/<str:city_id>/stats/', views.city_stats, name='city_stats'),
    path('', views.index, name='index'),
    path('api/qufen.geojson', views.qufen_geojson, name='qufen_geojson'),
    path('api/months/', views.available_months, name='available_months'),
    path('report/<str:level>/<str:code>/', views.region_report, name='region-report'),
    path('api/cells-for-band/', views.cells_for_band, name='cells-for-band'),
    path('cell-fields/', views.cell_fields_info, name='cell-fields'),
    path('geoserver-proxy/<path:path>', views.geoserver_proxy, name='geoserver-proxy'),
    path('api/unmatched-cells/', views.unmatched_cells, name='unmatched-cells'),
    path('api/band-groups-mapping/', views.band_groups_mapping, name='band_groups_mapping'),
    path('api/count-cells/', views.count_cells, name='count_cells'),
    path('api/isolated-cells/', views.isolated_cells, name='isolated_cells'),
    path('api/nearest-mobile/', views.nearest_mobile, name='nearest_mobile'),
    #path('api/agent/', views.agent_endpoint, name='agent_endpoint'),
    path('api/agent/', agent_views.agent_endpoint, name='agent_endpoint'),
    path('api/city-band-share-data/', views.city_band_share_data, name='city_band_share_data'),
    path('api/province-band-share-summary/', views.province_band_share_summary, name='province_band_share_summary'),
    path('api/new-cells/', views.new_cells, name='new_cells'),
    path('api/qufen-id/', views.qufen_id_by_name, name='qufen_id_by_name'),
    path('api/qufen-name/', views.qufen_name, name='qufen_name'),
    path('api/qufen-info/', views.qufen_info, name='qufen_info'),
    ]