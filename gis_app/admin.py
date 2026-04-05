from django.contrib.gis import admin
from .models import CellMeasurements, DataFileImportLog,CityRegionMapping 
from .models import FrequencyBandMapping # 假设模型名

@admin.register(CellMeasurements)
class CellMeasurementsAdmin(admin.GISModelAdmin):
    list_display = ('cell_id', 'cell_type', 'mnc', 'city_id', 'pt_month', 'rsrp_avg')
    list_filter = ('mnc', 'pt_month', 'city_id')
    search_fields = ('cell_id',)
    # GISModelAdmin 默认使用 OpenLayers 地图控件

@admin.register(DataFileImportLog)
class DataFileImportLogAdmin(admin.ModelAdmin):
    list_display = ('file_name', 'pt_month', 'city_code', 'record_count', 'import_status', 'created_at')
    list_filter = ('import_status', 'pt_month', 'city_code')
    search_fields = ('file_name',)
    readonly_fields = ('file_name', 'file_path', 'file_size_bytes', 'city_code', 'pt_month', 
                       'record_count', 'field_names', 'import_status', 'error_message', 'created_at', 'imported_at')

@admin.register(CityRegionMapping)
class CityRegionMappingAdmin(admin.ModelAdmin):
    list_display = ('city_code', 'city_name', 'level', 'parent_code', 'gis_qufen_county', 'created_at', 'updated_at')
    search_fields = ('city_code', 'city_name')
    list_filter = ('level',)
    readonly_fields = ('created_at', 'updated_at')  # 自动时间戳设为只读
    ordering = ('city_code',)

@admin.register(FrequencyBandMapping)
class FrequencyBandMappingAdmin(admin.ModelAdmin):
    list_display = ('earfcn', 'cell_type', 'band_name', 'frequency_range')
    list_filter = ('cell_type', 'frequency_range')
    search_fields = ('earfcn', 'band_name')
    ordering = ('earfcn', 'cell_type')