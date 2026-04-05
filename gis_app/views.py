import json
import logging
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.db.models import Count, Avg, F, ExpressionWrapper, FloatField
from .models import (
    Province, Citystate, CellMeasurements, GisQufen,
    RegionStats, CityRegionMapping, FrequencyBandMapping
)
import requests
from django.http import HttpResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET
from django.contrib.gis.geos import Polygon
from .models import CellMeasurementsWithBand
from django.db import connection
from django.contrib.gis.geos import GEOSGeometry
from django.db.models import Q, Count
from django.conf import settings

import subprocess
import tempfile
import os
import base64

from tencentcloud.common import credential
from tencentcloud.common.profile.client_profile import ClientProfile
from tencentcloud.common.profile.http_profile import HttpProfile
from tencentcloud.asr.v20190614 import asr_client, models

import hashlib
import base64
import json
import time
import requests
from django.conf import settings

from django.conf import settings


import subprocess
import tempfile
import os
import hashlib



# DeepSeek 配置
DEEPSEEK_API_KEY = getattr(settings, 'DEEPSEEK_API_KEY', '')
DEEPSEEK_ENDPOINT = 'https://api.deepseek.com/v1/chat/completions'


logger = logging.getLogger(__name__)

# -------------------- GIS 地图视图 --------------------

def province_geojson(request):
    """返回省界 GeoJSON"""
    features = []
    for obj in Province.objects.all():
        if obj.wkb_geometry:
            features.append({
                "type": "Feature",
                "geometry": json.loads(obj.wkb_geometry.geojson),
                "properties": {
                    "id": obj.id,
                    "name": obj.name,
                }
            })
    return JsonResponse({"type": "FeatureCollection", "features": features})

def citystate_geojson(request):
    """返回地市 GeoJSON"""
    features = []
    for obj in Citystate.objects.all():
        if obj.wkb_geometry:
            features.append({
                "type": "Feature",
                "geometry": json.loads(obj.wkb_geometry.geojson),
                "properties": {
                    "id": obj.id,
                    "name": obj.name,
                }
            })
    return JsonResponse({"type": "FeatureCollection", "features": features})

def cell_geojson(request):
    """
    返回基站 GeoJSON，支持按 mnc、pt_month、cell_type、city_id、county_id、enb_id、cell_id 过滤。
    如果提供 county_id，则进行空间过滤（点必须位于该区县面内）。
    """
    mnc = request.GET.get('mnc')
    pt_month = request.GET.get('pt_month')
    cell_type = request.GET.get('cell_type')
    city_id = request.GET.get('city_id')
    county_id = request.GET.get('county_id')
    enb_id = request.GET.get('enb_id')
    cell_id = request.GET.get('cell_id')
    limit = request.GET.get('limit', 10000)

    try:
        limit = int(limit)
    except ValueError:
        limit = 10000

    queryset = CellMeasurements.objects.all()

    if mnc:
        mnc_list = mnc.split(',')
        queryset = queryset.filter(mnc__in=mnc_list)
    if pt_month:
        queryset = queryset.filter(pt_month=pt_month)
    if cell_type:
        queryset = queryset.filter(cell_type=cell_type)
    if city_id:
        try:
            city_id = int(city_id)
            queryset = queryset.filter(city_id=city_id)
        except ValueError:
            pass
    if county_id:
        try:
            county = GisQufen.objects.get(id=county_id)
            queryset = queryset.filter(geom__within=county.wkb_geometry)
        except GisQufen.DoesNotExist:
            return JsonResponse({"type": "FeatureCollection", "features": []})
    if enb_id:
        try:
            enb_id = int(enb_id)
            queryset = queryset.filter(enb_id=enb_id)
        except ValueError:
            pass
    if cell_id:
        # cell_id 可能是字符串，直接过滤
        queryset = queryset.filter(cell_id=cell_id)

    queryset = queryset[:limit]

    features = []
    for obj in queryset:
        if obj.geom:
            poor_ratio = None
            if obj.num_all and obj.num_all > 0:
                poor_ratio = obj.num_poor_quality / obj.num_all
            features.append({
                "type": "Feature",
                "geometry": json.loads(obj.geom.geojson),
                "properties": {
                    "cell_id": obj.cell_id,
                    "cell_type": obj.cell_type,
                    "mnc": obj.mnc,
                    "rsrp_avg": obj.rsrp_avg,
                    "city_id": obj.city_id,
                    "pt_month": obj.pt_month,
                    "poor_ratio": poor_ratio,
                }
            })
    return JsonResponse({"type": "FeatureCollection", "features": features})

def city_stats(request, city_id):
    city_name = request.GET.get('name')
    if not city_name:
        return JsonResponse({'error': 'Missing city name parameter'}, status=400)

    try:
        city_code = int(city_id)
    except ValueError:
        return JsonResponse({'error': 'Invalid city code'}, status=400)

    qs = CellMeasurements.objects.filter(city_id=city_code)

    total = qs.count()
    mnc_stats = qs.values('mnc').annotate(
        count=Count('mnc'),
        avg_rsrp=Avg('rsrp_avg')
    ).order_by('mnc')

    avg_rsrp = qs.aggregate(Avg('rsrp_avg'))['rsrp_avg__avg']

    data = {
        'city_name': city_name,
        'total': total,
        'avg_rsrp': round(avg_rsrp, 2) if avg_rsrp else None,
        'mnc_stats': list(mnc_stats),
    }
    return JsonResponse(data)

def qufen_geojson(request):
    city_name = request.GET.get('city')
    queryset = GisQufen.objects.all()
    if city_name:
        queryset = queryset.filter(city=city_name)
    features = []
    for obj in queryset:
        if obj.wkb_geometry:
            features.append({
                "type": "Feature",
                "geometry": json.loads(obj.wkb_geometry.geojson),
                "properties": {
                    "id": obj.id,
                    "province": obj.province,
                    "city": obj.city,
                    "county": obj.county,
                }
            })
    return JsonResponse({"type": "FeatureCollection", "features": features})

def map_view(request):
    return render(request, 'gis_app/map.html')

def index(request):
    return render(request, 'index.html')

def available_months(request):
    months = CellMeasurements.objects.values_list('pt_month', flat=True).distinct().order_by('-pt_month')
    return JsonResponse(list(months), safe=False)

# -------------------- 报表视图 --------------------

def region_report(request, level, code):
    month = request.GET.get('month')
    network = request.GET.get('network', '4G')
    if network not in ['4G', '5G']:
        network = '4G'

    # 获取区域名称
    if level == 'province':
        region_name = '湖北省'
    elif level == 'city':
        try:
            region_name = CityRegionMapping.objects.get(city_code=code).city_name
        except CityRegionMapping.DoesNotExist:
            region_name = f'未知城市({code})'
    else:  # county
        try:
            region_name = GisQufen.objects.get(id=code).county
        except GisQufen.DoesNotExist:
            region_name = f'未知区县({code})'

    # 获取当前报表数据
    stats_qs = RegionStats.objects.filter(
        level=level,
        region_code=code,
        network_type=network
    )
    if month:
        stats = get_object_or_404(stats_qs, pt_month=month)
    else:
        stats = stats_qs.order_by('-pt_month').first()
        if not stats:
            stats = None
            current_month = None
        else:
            current_month = stats.pt_month

    # 所有可用月份（降序）
    months = RegionStats.objects.filter(
        level=level, region_code=code
    ).values_list('pt_month', flat=True).distinct().order_by('-pt_month')
    months_list = list(months)

    # 当前月份（字符串）
    current_month_str = stats.pt_month if stats else (month if month else None)
    # 上月月份（比当前月份小的最大月份）
    prev_month = None
    if current_month_str:
        for m in months_list:
            if m < current_month_str:
                prev_month = m
                break

    operator_names = {'0': '移动', '1': '联通', '11': '电信', 'other': '其他'}

    # ---------- 直方图数据（优先从 stats 读取，若缺失则实时计算） ----------
    histogram_data = {}
    quality_scores = {}  # 用于存储实时计算的质量得分
    if stats and stats.operator_stats:
        for mnc, op_stats in stats.operator_stats.items():
            if 'histogram' in op_stats:
                hist = op_stats['histogram']
                filled_hist = {str(i): hist.get(str(i), 0) for i in range(101)}
                histogram_data[operator_names.get(mnc, mnc)] = filled_hist

    # 如果 histogram_data 为空，则实时计算（fallback）
    if not histogram_data and stats and stats.pt_month:
        cell_type = '4' if network == '4G' else '5' if network == '5G' else None
        if cell_type:
            # 构建基础查询集（使用与规模相同的过滤规则）
            qs = CellMeasurements.objects.filter(pt_month=stats.pt_month, cell_type=cell_type)
            if level == 'city':
                qs = qs.filter(city_id=int(code))
            elif level == 'county':
                qs = qs.filter(qufen_id=code)

            # 应用与规模相同的过滤规则（移动全量，联通/电信在产权频段只计有效共享）
            qs = qs.filter(
                Q(mnc=0) |
                (Q(mnc=1) & (Q(band_name='800M', is_effective_shared=True) | ~Q(band_name='800M'))) |
                (Q(mnc=11) & (Q(band_name='900M', is_effective_shared=True) | ~Q(band_name='900M')))
            )

            for mnc, op_name in operator_names.items():
                if mnc not in ['0', '1', '11']:
                    continue
                op_qs = qs.filter(mnc=int(mnc))
                if not op_qs.exists():
                    continue
                hist = {str(i): 0 for i in range(101)}
                total_score = 0
                total_cells = 0
                for cell in op_qs.only('num_poor_quality', 'num_all'):
                    poor_ratio = cell.num_poor_quality / cell.num_all if cell.num_all else 0
                    bucket = int(poor_ratio * 100)
                    bucket = min(bucket, 100)
                    key = str(bucket)
                    hist[key] = hist.get(key, 0) + 1
                    total_cells += 1
                    if poor_ratio <= 0.1:
                        score = 10
                    elif poor_ratio <= 0.3:
                        score = 6
                    elif poor_ratio <= 0.5:
                        score = 3
                    else:
                        score = 0
                    total_score += score
                histogram_data[op_name] = hist
                quality_scores[op_name] = total_score / total_cells if total_cells else None

    # 质量分布
    quality_stats = stats.quality_stats if stats else {}
    quality_names = {'good': '优', 'normal': '良', 'medium': '中', 'poor': '差'}

    # 运营商对比数据
    operators = ['0', '1', '11', 'other']
    operator_cell_counts = []
    operator_avg_rsrp = []
    if stats and stats.operator_stats:
        for mnc in operators:
            op = stats.operator_stats.get(mnc, {})
            operator_cell_counts.append(op.get('cell_count', 0))
            operator_avg_rsrp.append(op.get('avg_rsrp', 0))
    else:
        operator_cell_counts = [0, 0, 0, 0]
        operator_avg_rsrp = [0, 0, 0, 0]

    # 弱覆盖Top10
    poor_top10 = []
    if month or (stats and stats.pt_month):
        target_month = month if month else stats.pt_month
        base_qs = CellMeasurements.objects.filter(pt_month=target_month)

        if level == 'city' and code:
            base_qs = base_qs.filter(city_id=code)
        elif level == 'county' and code:
            base_qs = base_qs.filter(qufen_id=code)

        if network == '4G':
            base_qs = base_qs.filter(cell_type='4')
        elif network == '5G':
            base_qs = base_qs.filter(cell_type='5')

        base_qs = base_qs.exclude(num_all=0)

        poor_qs = base_qs.annotate(
            poor_ratio=ExpressionWrapper(
                F('num_poor_quality') * 1.0 / F('num_all'),
                output_field=FloatField()
            )
        ).order_by('-poor_ratio').values(
            'cell_id', 'mnc', 'rsrp_avg', 'sinr_avg', 'poor_ratio'
        )[:10]

        for cell in poor_qs:
            poor_top10.append({
                'cell_id': cell['cell_id'],
                'operator': operator_names.get(str(cell['mnc']), '其他'),
                'rsrp_avg': cell['rsrp_avg'],
                'sinr_avg': cell['sinr_avg'],
                'poor_ratio': round(cell['poor_ratio'], 4)
            })

    # 序列化 JSON
    operator_stats_json = json.dumps(stats.operator_stats) if stats and stats.operator_stats else '{}'
    histogram_data_json = json.dumps(histogram_data) if histogram_data else '{}'
    quality_stats_json = json.dumps(quality_stats) if quality_stats else '{}'
    operator_names_json = json.dumps(operator_names)

    # 下级区域数据（规模表格）
    sub_regions = []
    if level == 'province':
        city_qs = RegionStats.objects.filter(
            level='city',
            pt_month=stats.pt_month if stats else month,
            network_type=network
        )
        for city in city_qs:
            city_name = city.region_name
            region_code = city.region_code
            cell_counts = {
                '移动': city.operator_stats.get('0', {}).get('cell_count', 0),
                '联通': city.operator_stats.get('1', {}).get('cell_count', 0),
                '电信': city.operator_stats.get('11', {}).get('cell_count', 0),
            }
            # 获取上月数据
            prev_cells = {'移动': 0, '联通': 0, '电信': 0}
            if prev_month:
                prev_stats = RegionStats.objects.filter(
                    level='city',
                    region_code=region_code,
                    pt_month=prev_month,
                    network_type=network
                ).first()
                if prev_stats and prev_stats.operator_stats:
                    prev_cells['移动'] = prev_stats.operator_stats.get('0', {}).get('cell_count', 0)
                    prev_cells['联通'] = prev_stats.operator_stats.get('1', {}).get('cell_count', 0)
                    prev_cells['电信'] = prev_stats.operator_stats.get('11', {}).get('cell_count', 0)
            sub_regions.append({
                'name': city_name,
                'code': region_code,
                'cells': cell_counts,
                'prev_cells': prev_cells,
                'total': sum(cell_counts.values())
            })
    elif level == 'city':
        city_base_name = region_name.replace('市', '')
        county_qs = GisQufen.objects.filter(city__icontains=city_base_name)
        county_ids = county_qs.values_list('id', flat=True)
        county_stats = RegionStats.objects.filter(
            level='county',
            region_code__in=county_ids,
            pt_month=stats.pt_month if stats else month,
            network_type=network
        )
        for county in county_stats:
            county_name = county.region_name
            region_code = county.region_code
            cell_counts = {
                '移动': county.operator_stats.get('0', {}).get('cell_count', 0),
                '联通': county.operator_stats.get('1', {}).get('cell_count', 0),
                '电信': county.operator_stats.get('11', {}).get('cell_count', 0),
            }
            prev_cells = {'移动': 0, '联通': 0, '电信': 0}
            if prev_month:
                prev_stats = RegionStats.objects.filter(
                    level='county',
                    region_code=region_code,
                    pt_month=prev_month,
                    network_type=network
                ).first()
                if prev_stats and prev_stats.operator_stats:
                    prev_cells['移动'] = prev_stats.operator_stats.get('0', {}).get('cell_count', 0)
                    prev_cells['联通'] = prev_stats.operator_stats.get('1', {}).get('cell_count', 0)
                    prev_cells['电信'] = prev_stats.operator_stats.get('11', {}).get('cell_count', 0)
            sub_regions.append({
                'name': county_name,
                'code': region_code,
                'cells': cell_counts,
                'prev_cells': prev_cells,
                'total': sum(cell_counts.values())
            })
    else:
        pass

    # 计算上月总计（用于表格）
    prev_total_mobile = sum(sub['prev_cells']['移动'] for sub in sub_regions)
    prev_total_unicom = sum(sub['prev_cells']['联通'] for sub in sub_regions)
    prev_total_telecom = sum(sub['prev_cells']['电信'] for sub in sub_regions)
    prev_total = prev_total_mobile + prev_total_unicom + prev_total_telecom

    # ---------- 缺失经纬度统计（分运营商） ----------
    missing_geom_mobile = missing_geom_unicom = missing_geom_telecom = missing_geom_total = 0

    if current_month_str:
        cell_type_filter = '4' if network == '4G' else '5' if network == '5G' else None
        if cell_type_filter:
            qs_base = CellMeasurements.objects.filter(pt_month=current_month_str, cell_type=cell_type_filter)
            if level == 'city':
                qs_base = qs_base.filter(city_id=int(code))
            elif level == 'county':
                qs_base = qs_base.filter(qufen_id=code)
            missing_qs = qs_base.filter(Q(lon__isnull=True) | Q(lat__isnull=True))
            missing_stats = missing_qs.values('mnc').annotate(count=Count('id')).order_by('mnc')
            missing_dict = {stat['mnc']: stat['count'] for stat in missing_stats}
            missing_geom_mobile = missing_dict.get(0, 0)
            missing_geom_unicom = missing_dict.get(1, 0)
            missing_geom_telecom = missing_dict.get(11, 0)
            missing_geom_total = sum(missing_dict.values())

    # 在市级报表中，原有的未匹配区县统计保持不变
    unmatched_geom_count = 0
    unmatched_qufen_count = 0

    if level == 'city' and stats and stats.pt_month:
        target_month = stats.pt_month
        city_code_int = int(code)
        if network == '4G':
            cell_type_filter = '4'
        elif network == '5G':
            cell_type_filter = '5'
        else:
            cell_type_filter = None

        qs_base = CellMeasurements.objects.filter(
            pt_month=target_month,
            city_id=city_code_int
        )
        if cell_type_filter:
            qs_base = qs_base.filter(cell_type=cell_type_filter)

        unmatched_geom = qs_base.filter(lon__isnull=True, lat__isnull=True).count()
        unmatched_qufen = qs_base.filter(qufen_id__isnull=True).count()

        unmatched_geom_count = unmatched_geom
        unmatched_qufen_count = unmatched_qufen

    # 提取总量变量（供模板汇总行使用）
    total_mobile = total_unicom = total_telecom = 0
    if stats and stats.operator_stats:
        total_mobile = stats.operator_stats.get('0', {}).get('cell_count', 0)
        total_unicom = stats.operator_stats.get('1', {}).get('cell_count', 0)
        total_telecom = stats.operator_stats.get('11', {}).get('cell_count', 0)

    # ---------- 电联共享数据 ----------
    stats_4g = RegionStats.objects.filter(level=level, region_code=code, pt_month=month, network_type='4G').first()
    stats_5g = RegionStats.objects.filter(level=level, region_code=code, pt_month=month, network_type='5G').first()

    share_data_combined = {}
    if stats_4g and stats_4g.share_stats:
        for band, band_data in stats_4g.share_stats.items():
            for ctype, metrics in band_data.items():
                share_data_combined.setdefault(band, {})[ctype] = metrics
    if stats_5g and stats_5g.share_stats:
        for band, band_data in stats_5g.share_stats.items():
            for ctype, metrics in band_data.items():
                share_data_combined.setdefault(band, {})[ctype] = metrics

    def fmt(val):
        if val is None:
            return "-"
        return f"{val*100:.1f}%"

    bands_info = [
        {'name': '800M', 'owner': '电信'},
        {'name': '900M', 'owner': '联通'},
        {'name': '1800M', 'owner': '双方共享'},
        {'name': '2.1G', 'owner': '双方共享'},
        {'name': '3.5G', 'owner': '双方共享'},
    ]

    share_rows = []
    if share_data_combined:
        for info in bands_info:
            band = info['name']
            owner = info['owner']

            data_4g = share_data_combined.get(band, {}).get('4', {})
            data_5g = share_data_combined.get(band, {}).get('5', {})

            telecom_4g = data_4g.get('telecom', 0)
            unicom_4g = data_4g.get('unicom', 0)
            telecom_5g = data_5g.get('telecom', 0)
            unicom_5g = data_5g.get('unicom', 0)

            # 根据频段归属，直接使用对方小区数作为共享基站数
            if band == '800M':
                # 800M 归属电信，共享基站数 = 联通小区数
                shared_4g = unicom_4g
                shared_5g = unicom_5g
            elif band == '900M':
                # 900M 归属联通，共享基站数 = 电信小区数
                shared_4g = telecom_4g
                shared_5g = telecom_5g
            else:
                # 其他频段使用原始共享计数
                shared_4g = data_4g.get('shared', 0)
                shared_5g = data_5g.get('shared', 0)

            if band == '1800M':
                telecom_5g = 0
                unicom_5g = 0
                shared_5g = 0

            # 重耕比例（保持不变）
            if band == '800M':
                reform_tele = (telecom_5g / telecom_4g) if telecom_4g else None
                reform_uni = None
            elif band == '900M':
                reform_tele = None
                reform_uni = (unicom_5g / unicom_4g) if unicom_4g else None
            elif band == '2.1G':
                reform_tele = (telecom_5g / (telecom_4g + telecom_5g)) if (telecom_4g + telecom_5g) else None
                reform_uni = (unicom_5g / (unicom_4g + unicom_5g)) if (unicom_4g + unicom_5g) else None
            else:
                reform_tele = None
                reform_uni = None

            # 计算共享比例（根据业务规则，仅显示归属方另一侧的比例）
            if band == '800M':
                # 800M 只显示联通侧比例，分母为电信小区数
                share_tele_4g = None
                share_tele_5g = None
                share_uni_4g = (unicom_4g / telecom_4g) if telecom_4g else None
                share_uni_5g = (unicom_5g / telecom_5g) if telecom_5g else None
            elif band == '900M':
                # 900M 只显示电信侧比例，分母为联通小区数
                share_tele_4g = (telecom_4g / unicom_4g) if unicom_4g else None
                share_tele_5g = (telecom_5g / unicom_5g) if unicom_5g else None
                share_uni_4g = None
                share_uni_5g = None
            else:
                # 其他频段显示双侧
                share_tele_4g = (shared_4g / telecom_4g) if telecom_4g else None
                share_tele_5g = (shared_5g / telecom_5g) if telecom_5g else None
                share_uni_4g = (shared_4g / unicom_4g) if unicom_4g else None
                share_uni_5g = (shared_5g / unicom_5g) if unicom_5g else None

            # 格式化字符串
            telecom_cells = f"{telecom_4g}/{telecom_5g}" if telecom_5g != 0 else f"{telecom_4g}/-"
            unicom_cells = f"{unicom_4g}/{unicom_5g}" if unicom_5g != 0 else f"{unicom_4g}/-"
            shared_cells = f"{shared_4g}/{shared_5g}" if shared_5g != 0 else f"{shared_4g}/-"

            reform_str = f"{fmt(reform_tele)}/{fmt(reform_uni)}"

            # 根据归属决定显示哪一侧的比例
            if owner == '电信':
                share_tele_str = "-"
                share_uni_str = f"{fmt(share_uni_4g)}(4G),{fmt(share_uni_5g)}(5G)" if (share_uni_4g is not None or share_uni_5g is not None) else "-"
            elif owner == '联通':
                share_tele_str = f"{fmt(share_tele_4g)}(4G),{fmt(share_tele_5g)}(5G)" if (share_tele_4g is not None or share_tele_5g is not None) else "-"
                share_uni_str = "-"
            else:
                share_tele_str = f"{fmt(share_tele_4g)}(4G),{fmt(share_tele_5g)}(5G)" if (share_tele_4g is not None or share_tele_5g is not None) else "-"
                share_uni_str = f"{fmt(share_uni_4g)}(4G),{fmt(share_uni_5g)}(5G)" if (share_uni_4g is not None or share_uni_5g is not None) else "-"

            # 合并显示
            if share_tele_str == "-" and share_uni_str == "-":
                share_str = "-"
            elif share_tele_str == "-":
                share_str = share_uni_str
            elif share_uni_str == "-":
                share_str = share_tele_str
            else:
                share_str = f"{share_tele_str} / {share_uni_str}"

            share_rows.append({
                'band': band,
                'telecom_cells': telecom_cells,
                'unicom_cells': unicom_cells,
                'shared_cells': shared_cells,
                'reform_str': reform_str,
                'share_str': share_str,
                'owner': owner,
            })
    else:
        # 空数据占位
        share_rows = [
            {'band': '800M', 'telecom_cells': '0/-', 'unicom_cells': '0/-', 'shared_cells': '-', 'reform_str': '-/-', 'share_str': '-', 'owner': '电信'},
            {'band': '900M', 'telecom_cells': '0/-', 'unicom_cells': '0/-', 'shared_cells': '-', 'reform_str': '-/-', 'share_str': '-', 'owner': '联通'},
            {'band': '1800M', 'telecom_cells': '0/-', 'unicom_cells': '0/-', 'shared_cells': '0/-', 'reform_str': '-/-', 'share_str': '-', 'owner': '双方共享'},
            {'band': '2.1G', 'telecom_cells': '0/-', 'unicom_cells': '0/-', 'shared_cells': '0/-', 'reform_str': '-/-', 'share_str': '-', 'owner': '双方共享'},
            {'band': '3.5G', 'telecom_cells': '0/-', 'unicom_cells': '0/-', 'shared_cells': '0/-', 'reform_str': '-/-', 'share_str': '-', 'owner': '双方共享'},
        ]

    # ---------- 全省区县规模排序数据 ----------
       # ---------- 区县规模排序数据 ----------
    county_ranking = []
    if level == 'province':
        county_stats = RegionStats.objects.filter(
            level='county',
            pt_month=current_month_str,
            network_type=network
        )
        for cs in county_stats:
            mobile = cs.operator_stats.get('0', {}).get('cell_count', 0)
            telecom = cs.operator_stats.get('11', {}).get('cell_count', 0)
            if telecom == 0:
                ratio = None
            else:
                ratio = mobile / telecom * 100
            county_ranking.append({
                'name': cs.region_name,
                'mobile': mobile,
                'telecom': telecom,
                'ratio': ratio,
            })
        county_ranking.sort(key=lambda x: (x['ratio'] is None, x['ratio'] if x['ratio'] is not None else float('inf')))
        for idx, item in enumerate(county_ranking, start=1):
            item['rank'] = idx
        county_ranking_json = json.dumps(county_ranking, ensure_ascii=False)
    elif level == 'city':
        # 获取该市所有区县的 RegionStats 记录
        county_codes = [sub['code'] for sub in sub_regions if sub['code']]  # sub_regions 已在前面定义
        if county_codes:
            county_stats = RegionStats.objects.filter(
                level='county',
                region_code__in=county_codes,
                pt_month=current_month_str,
                network_type=network
            )
            for cs in county_stats:
                mobile = cs.operator_stats.get('0', {}).get('cell_count', 0)
                telecom = cs.operator_stats.get('11', {}).get('cell_count', 0)
                if telecom == 0:
                    ratio = None
                else:
                    ratio = mobile / telecom * 100
                county_ranking.append({
                    'name': cs.region_name,
                    'mobile': mobile,
                    'telecom': telecom,
                    'ratio': ratio,
                })
            # 按比例升序排序，None 放最后
            county_ranking.sort(key=lambda x: (x['ratio'] is None, x['ratio'] if x['ratio'] is not None else float('inf')))
            for idx, item in enumerate(county_ranking, start=1):
                item['rank'] = idx
        county_ranking_json = json.dumps(county_ranking, ensure_ascii=False)
    else:
        county_ranking_json = '[]'

    context = {
        'level': level,
        'code': code,
        'region_name': region_name,
        'current_month': stats.pt_month if stats else month,
        'months': months,
        'network': network,
        'stats': stats,
        'operator_names': operator_names,
        'operator_cell_counts': operator_cell_counts,
        'operator_avg_rsrp': operator_avg_rsrp,
        'histogram_data': histogram_data,
        'quality_stats': quality_stats,
        'quality_names': quality_names,
        'poor_top10': poor_top10,
        'operator_stats_json': operator_stats_json,
        'histogram_data_json': histogram_data_json,
        'quality_stats_json': quality_stats_json,
        'operator_names_json': operator_names_json,
        'sub_regions': sub_regions,
        'total_mobile': total_mobile,
        'total_unicom': total_unicom,
        'total_telecom': total_telecom,
        'share_rows': share_rows,
        'unmatched_geom_count': unmatched_geom_count,
        'unmatched_qufen_count': unmatched_qufen_count,
        'prev_month': prev_month,
        'prev_total_mobile': prev_total_mobile,
        'prev_total_unicom': prev_total_unicom,
        'prev_total_telecom': prev_total_telecom,
        'prev_total': prev_total,
        'county_ranking': county_ranking_json,
        'missing_geom_mobile': missing_geom_mobile,
        'missing_geom_unicom': missing_geom_unicom,
        'missing_geom_telecom': missing_geom_telecom,
        'missing_geom_total': missing_geom_total,
    }
    return render(request, 'gis_app/region_report.html', context)
# -------------------- 频段图层接口 --------------------

def cells_for_band(request):
    try:
        month = request.GET.get('month')
        city_id = request.GET.get('city_id')
        band = request.GET.get('band')
        if not all([month, city_id, band]):
            return JsonResponse({'error': '缺少参数 month, city_id, band'}, status=400)

        earfcn_4g = FrequencyBandMapping.objects.filter(band_name=band, cell_type='4').values_list('earfcn', flat=True)
        earfcn_5g = FrequencyBandMapping.objects.filter(band_name=band, cell_type='5').values_list('earfcn', flat=True)
        earfcn_list = list(earfcn_4g) + list(earfcn_5g)

        if not earfcn_list:
            return JsonResponse({'type': 'FeatureCollection', 'features': []})

        qs = CellMeasurements.objects.filter(
            pt_month=month,
            qufen_id=city_id,
            earfcn__in=earfcn_list
        ).only('id', 'cell_type', 'mnc', 'is_shared', 'geom', 'enb_id', 'cell_id')

        features = []
        for cell in qs:
            if cell.geom is None:
                continue
            props = {
                'cell_id': cell.cell_id,
                'cell_type': cell.cell_type,
                'mnc': cell.mnc,
                'is_shared': cell.is_shared,
                'enb_id': cell.enb_id,
                'band': band,
            }
            features.append({
                'type': 'Feature',
                'geometry': json.loads(cell.geom.geojson),
                'properties': props,
            })
        return JsonResponse({'type': 'FeatureCollection', 'features': features})
    except Exception as e:
        logger.exception("cells_for_band error")
        return JsonResponse({'error': str(e)}, status=500)

def cell_fields_info(request):
    next_url = request.GET.get('next', '/')  # 默认返回首页
    fields = CellMeasurements._meta.get_fields()
    field_info = []
    for field in fields:
        info = {
            'name': field.name,
            'verbose_name': getattr(field, 'verbose_name', field.name),
            'type': field.get_internal_type(),
            'null': field.null,
            'blank': field.blank,
            'help_text': getattr(field, 'help_text', ''),
        }
        field_info.append(info)
    return render(request, 'gis_app/cell_fields.html', {
        'fields': field_info,
        'next_url': next_url,
    })



def unmatched_cells(request):
    month = request.GET.get('month')
    bbox = request.GET.get('bbox')
    limit = int(request.GET.get('limit', 5000))

    if not month:
        return JsonResponse({'error': '缺少 month 参数'}, status=400)

    qs = CellMeasurements.objects.filter(pt_month=month, qufen_id__isnull=True, geom__isnull=False)

    if bbox:
        try:
            minx, miny, maxx, maxy = map(float, bbox.split(','))
            bbox_polygon = Polygon.from_bbox((minx, miny, maxx, maxy))
            qs = qs.filter(geom__within=bbox_polygon)
        except Exception as e:
            # 忽略解析错误，不添加空间过滤
            pass

    qs = qs[:limit]

    features = []
    for obj in qs:
        features.append({
            "type": "Feature",
            "geometry": json.loads(obj.geom.geojson),
            "properties": {
                "cell_id": obj.cell_id,
                "cell_type": obj.cell_type,
                "mnc": obj.mnc,
                "rsrp_avg": obj.rsrp_avg,
            }
        })
    return JsonResponse({"type": "FeatureCollection", "features": features})

def band_groups_mapping(request):
    """
    返回基于 frequency_band_mapping 表的频段分组（低频/中频/高频）
    可选参数 network: '4G' 或 '5G'，若不提供则返回所有制式的频段（去重）
    """
    network = request.GET.get('network')
    qs = FrequencyBandMapping.objects.all()
    if network and network in ['4G', '5G']:
        qs = qs.filter(cell_type=network[0])  # cell_type 存储 '4' 或 '5'
    # 获取不同的 band_name 及其频率分类
    distinct_bands = qs.values('band_name', 'frequency_range').distinct()
    groups = {'low': [], 'mid': [], 'high': [], 'unknown': []}
    for item in distinct_bands:
        band = item['band_name']
        range_type = item['frequency_range']
        if range_type in groups:
            groups[range_type].append(band)
        else:
            groups['unknown'].append(band)
    # 构造返回数据，过滤空分组，将英文key转为中文名称
    result = []
    range_names = {'low': '低频', 'mid': '中频', 'high': '高频'}
    for key in ['low', 'mid', 'high']:
        if groups[key]:
            result.append({
                'name': range_names[key],
                'bands': sorted(groups[key])
            })
    return JsonResponse({'groups': result})

def expand_band_keys(band_keys):
    """将聚合键名列表转换为实际频段列表"""
    band_mapping = {
        '700M': ['700M'],
        '800M': ['800M'],
        '900M': ['900M'],
        '1800M': ['1800M', '高铁1800M'],
        '2.1G': ['2.1G'],
        '2.6G': ['2.6G', '2.6G 60M', '高铁2.6G 60M', '高铁2.6G 100M', '高铁D3', 'D1', 'D2', 'D3', 'D7', 'D8'],
        'A': ['A'],
        'F': ['F1', 'F2', '高铁F1'],
        'E': ['E1', 'E2', 'E3'],
        '3.5G': ['3.5G', '高铁3.5G'],
        '4.9G': ['4.9G']
    }
    expanded = []
    for key in band_keys:
        if key in band_mapping:
            expanded.extend(band_mapping[key])
        else:
            expanded.append(key)  # 兜底
    return list(set(expanded))  # 去重

def count_cells(request):
    try:
        month = request.GET.get('month')
        qufen_id = request.GET.get('qufen_id')
        operators_str = request.GET.get('operators')
        networks_str = request.GET.get('networks')
        bands_str = request.GET.get('bands')

        if not month:
            return JsonResponse({'error': '缺少 month 参数'}, status=400)

        # 构建 SQL 直接查询 cell_measurements_new 并关联频段映射表
        sql = """
            WITH base AS (
                SELECT 
                    cm.mnc,
                    cm.cell_id,
                    cm.cell_type,
                    fbm.band_name
                FROM gis.cell_measurements_new cm
                LEFT JOIN gis.frequency_band_mapping fbm 
                    ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                WHERE cm.pt_month = %s
        """
        params = [month]

        if qufen_id:
            sql += " AND cm.qufen_id = %s"
            params.append(qufen_id)

        if operators_str:
            ops = [int(x) for x in operators_str.split(',') if x]
            if ops:
                placeholders = ','.join(['%s'] * len(ops))
                sql += f" AND cm.mnc IN ({placeholders})"
                params.extend(ops)

        if networks_str:
            nets = [x for x in networks_str.split(',') if x]
            if nets:
                placeholders = ','.join(['%s'] * len(nets))
                sql += f" AND cm.cell_type IN ({placeholders})"
                params.extend(nets)

        if bands_str:
            bands = [x for x in bands_str.split(',') if x]
            if bands:
                placeholders = ','.join(['%s'] * len(bands))
                sql += f" AND fbm.band_name IN ({placeholders})"
                params.extend(bands)

        sql += " ) SELECT mnc, cell_type, COUNT(DISTINCT cell_id) as cnt FROM base GROUP BY mnc, cell_type"

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()

        total_count = 0
        details = {}
        operator_names = {0: '移动', 1: '联通', 11: '电信'}
        for mnc, cell_type, cnt in rows:
            total_count += cnt
            if mnc not in details:
                details[mnc] = {}
            details[mnc][cell_type] = cnt

        return JsonResponse({
            'total': total_count,
            'details': details,
            'operator_names': operator_names,
        })
    except Exception as e:
        logger.exception("count_cells 错误")
        return JsonResponse({'error': str(e)}, status=500)

def isolated_cells(request):
    month = request.GET.get('month')
    qufen_id = request.GET.get('qufen_id')
    operators_str = request.GET.get('operators')
    networks_str = request.GET.get('networks')
    bands_str = request.GET.get('bands')
    radius = request.GET.get('radius', '500')
    bbox = request.GET.get('bbox')  # minx,miny,maxx,maxy

    if not month:
        return JsonResponse({'error': '缺少 month 参数'}, status=400)

    # ---------- 电联基站筛选条件（包含用户选择） ----------
    cu_filters = [f"pt_month = {month}"]
    if qufen_id and not bbox:
        cu_filters.append(f"qufen_id = '{qufen_id}'")
    if operators_str:
        operators = [int(x) for x in operators_str.split(',') if x]
        if operators:
            cu_filters.append(f"mnc IN ({','.join(map(str, operators))})")
    else:
        cu_filters.append("mnc IN (1,11)")   # 默认电联
    if networks_str:
        networks = [f"'{x}'" for x in networks_str.split(',') if x]
        if networks:
            cu_filters.append(f"cell_type IN ({','.join(networks)})")
    if bands_str:
        bands = [f"'{x}'" for x in bands_str.split(',') if x]
        if bands:
            cu_filters.append(f"band_name IN ({','.join(bands)})")
    cu_where = " AND ".join(cu_filters)

    # ---------- 移动基站筛选条件（仅月份，忽略用户选择） ----------
    mobile_filters = [f"pt_month = {month}"]
    mobile_where = " AND ".join(mobile_filters)

    if bbox:
        try:
            coords = [float(x) for x in bbox.split(',')]
            if len(coords) != 4:
                raise ValueError
            minx, miny, maxx, maxy = coords
        except:
            return JsonResponse({'error': 'bbox 格式错误，应为 minx,miny,maxx,maxy'}, status=400)

        try:
            radius = float(radius)
        except ValueError:
            radius = 500.0

        sql = f"""
            WITH mobile AS (
                SELECT geom FROM gis.cell_measurements_with_band
                WHERE {mobile_where}
                  AND ST_Within(geom, ST_MakeEnvelope(%s, %s, %s, %s, 4326))
            ),
            cu AS (
                SELECT * FROM gis.cell_measurements_with_band
                WHERE {cu_where}
                  AND ST_Within(geom, ST_MakeEnvelope(%s, %s, %s, %s, 4326))
            )
            SELECT cu.*
            FROM cu
            LEFT JOIN LATERAL (
                SELECT 1 FROM mobile
                WHERE ST_DWithin(cu.geom::geography, mobile.geom::geography, %s)
                LIMIT 1
            ) m ON true
            WHERE m IS NULL;
        """
        params = [minx, miny, maxx, maxy, minx, miny, maxx, maxy, radius]
    else:
        return JsonResponse({'error': '缺少 bbox 参数'}, status=400)

    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        features = []
        geom_col = 'geom'
        for row in rows:
            row_dict = dict(zip(columns, row))
            geom_wkt = row_dict.get(geom_col)
            geom_json = None
            if geom_wkt:
                geom = GEOSGeometry(geom_wkt) if isinstance(geom_wkt, str) else geom_wkt
                geom_json = json.loads(geom.geojson) if geom else None
            props = {k: v for k, v in row_dict.items() if k != geom_col}
            features.append({
                'type': 'Feature',
                'geometry': geom_json,
                'properties': props
            })
        geojson = {'type': 'FeatureCollection', 'features': features}
        return JsonResponse(geojson)

def nearest_mobile(request):
    """
    查找距离给定电联基站最近的移动基站。
    参数：
        lon, lat: 电联基站的经纬度（必填）
        month: 月份（必填）
        qufen_id: 区县ID（可选，用于限定范围）
        networks: 逗号分隔的网络制式（例如 "4,5"）
        bands: 逗号分隔的频段名称
    """
    lon = request.GET.get('lon')
    lat = request.GET.get('lat')
    month = request.GET.get('month')
    qufen_id = request.GET.get('qufen_id')
    networks_str = request.GET.get('networks')
    bands_str = request.GET.get('bands')

    if not all([lon, lat, month]):
        return JsonResponse({'error': '缺少必要参数 (lon, lat, month)'}, status=400)

    try:
        lon = float(lon)
        lat = float(lat)
    except ValueError:
        return JsonResponse({'error': 'lon, lat 必须是数字'}, status=400)

    # 构建移动基站的筛选条件
    filters = [f"pt_month = {month}", "mnc = 0"]  # 移动
    if qufen_id:
        filters.append(f"qufen_id = '{qufen_id}'")
    if networks_str:
        networks = [f"'{x}'" for x in networks_str.split(',') if x]
        if networks:
            filters.append(f"cell_type IN ({','.join(networks)})")
    if bands_str:
        bands = [f"'{x}'" for x in bands_str.split(',') if x]
        if bands:
            filters.append(f"band_name IN ({','.join(bands)})")

    where_clause = " AND ".join(filters)

    # 使用 ST_Distance 找到最近的一个移动基站
    sql = f"""
        SELECT geom, ST_DistanceSphere(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326)) AS distance
        FROM gis.cell_measurements_with_band
        WHERE {where_clause}
        ORDER BY geom <-> ST_SetSRID(ST_MakePoint(%s, %s), 4326)
        LIMIT 1;
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [lon, lat, lon, lat])
        row = cursor.fetchone()
        if not row:
            return JsonResponse({'error': '未找到符合条件的移动基站'}, status=404)
        geom_wkt = row[0]  # 可能是 WKT 字符串或 GEOSGeometry 对象
        distance = row[1]
        if isinstance(geom_wkt, str):
            geom = GEOSGeometry(geom_wkt)
        else:
            geom = geom_wkt
        geom_json = json.loads(geom.geojson) if geom else None
        return JsonResponse({
            'geom': geom_json,
            'distance': distance
        })

# ==================== 智能助手相关函数 ====================

def get_city_id_by_name(city_name):
    """根据城市名称获取 city_id（从 CityRegionMapping 表）"""
    try:
        from .models import CityRegionMapping
        mapping = CityRegionMapping.objects.filter(city_name__icontains=city_name).first()
        return mapping.city_code if mapping else None
    except Exception as e:
        logger.exception(f"查询城市ID失败: {e}")
        return None

def get_qufen_id_by_name(county_name):
    """根据区县名称获取 qufen_id（从 GisQufen 表）"""
    try:
        from .models import GisQufen
        qufen = GisQufen.objects.filter(county__icontains=county_name).first()
        return qufen.id if qufen else None
    except Exception as e:
        logger.exception(f"查询区县ID失败: {e}")
        return None

def execute_safe_query(params):
    """
    根据参数执行安全查询，返回数据。
    如果 query_type 为 'count'，返回整数总数；
    否则返回数据列表（最多100条）。
    """
    # 兼容单数 operator 字段
    if 'operator' in params and not params.get('operators'):
        params['operators'] = [params['operator']]

    region = params.get('region')
    month = params.get('month')
    if month is None:
        month = '202602'          # 默认月份
    operators = params.get('operators', [])
    networks = params.get('networks', [])
    bands = params.get('bands', [])
    query_type = params.get('query_type', 'count')  # 默认 count

    if not region:
        return [] if query_type == 'list' else {'count': 0}

    # 先尝试按城市名称匹配
    city_id = get_city_id_by_name(region)
    if city_id:
        filters = [f"pt_month = {month}", f"city_id = {city_id}"]
    else:
        # 未匹配到城市，再尝试按区县名称匹配
        qufen_id = get_qufen_id_by_name(region)
        if qufen_id:
            filters = [f"pt_month = {month}", f"qufen_id = '{qufen_id}'"]
        else:
            return [] if query_type == 'list' else {'count': 0}

    # 添加运营商筛选
    if operators:
        mnc_map = {'移动': 0, '联通': 1, '电信': 11}
        mnc_list = [str(mnc_map[op]) for op in operators if op in mnc_map]
        if mnc_list:
            filters.append(f"mnc IN ({','.join(mnc_list)})")
    # 添加网络制式筛选（必须加引号）
    if networks:
        net_map = {'4G': '4', '5G': '5'}
        net_list = [f"'{net_map[net]}'" for net in networks if net in net_map]   # 注意这里加了单引号
        if net_list:
            filters.append(f"cell_type IN ({','.join(net_list)})")
    # 添加频段筛选
    if bands:
        band_list = [f"'{b}'" for b in bands]
        if band_list:
            filters.append(f"band_name IN ({','.join(band_list)})")

    where_clause = " AND ".join(filters)

    if query_type == 'count':
        sql = f"SELECT COUNT(*) FROM gis.cell_measurements_with_band WHERE {where_clause}"
        with connection.cursor() as cursor:
            cursor.execute(sql)
            count = cursor.fetchone()[0]
            return {'count': count}
    else:
        sql = f"""
            SELECT cell_id, enb_id, mnc, cell_type, band_name
            FROM gis.cell_measurements_with_band
            WHERE {where_clause}
            LIMIT 100
        """
        with connection.cursor() as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
            columns = [col[0] for col in cursor.description]
            data = [dict(zip(columns, row)) for row in rows]
            return data


def build_report_url(params):
    level = params.get('level', 'province')
    code = params.get('code')
    network = params.get('network', '4G')
    month = params.get('month', '202602')
    
    # 如果 code 为空，根据 level 设置默认 code
    if not code:
        if level == 'province':
            code = '420000'
        elif level == 'city':
            # 这里需要根据实际业务设置默认城市，或者从 session 获取当前城市
            code = '420100'  # 示例：武汉
        elif level == 'county':
            code = 'WGWH2M00000042'  # 示例：武汉某区县
    return f'/gis/report/{level}/{code}/?month={month}&network={network}'


@require_GET
def city_band_share_data(request):
    city_id = request.GET.get('city_id')
    county_id = request.GET.get('county_id')
    month = request.GET.get('month')
    network = request.GET.get('network')
    band = request.GET.get('band')
    ratio_type = request.GET.get('ratio_type')   # 虽然保留，但不再用于过滤，仅用于前端展示

    if not all([month, network, band, ratio_type]) or (not city_id and not county_id):
        return JsonResponse({'error': '缺少必要参数'}, status=400)

    cell_type = '4' if network == '4G' else '5'

    if county_id:
        location_condition = "cm.qufen_id = %s"
        location_value = county_id
    else:
        location_condition = "cm.city_id = %s"
        location_value = city_id

    sql = f"""
        SELECT 
            cm.cell_id,
            cm.num_all AS telecom_num,
            u.num_all AS unicom_num,
            (CASE WHEN %s = '800M' THEN u.num_all::float / NULLIF(cm.num_all, 0)
                  ELSE cm.num_all::float / NULLIF(u.num_all, 0) END) AS ratio
        FROM (
            SELECT cell_id, num_all
            FROM gis.cell_measurements_new cm
            LEFT JOIN gis.frequency_band_mapping fbm ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
            WHERE cm.pt_month = %s
              AND {location_condition}
              AND cm.mnc = 11
              AND cm.cell_type = %s
              AND fbm.band_name = %s
              AND cm.is_shared = true
        ) cm
        INNER JOIN (
            SELECT cell_id, num_all
            FROM gis.cell_measurements_new cm
            LEFT JOIN gis.frequency_band_mapping fbm ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
            WHERE cm.pt_month = %s
              AND {location_condition}
              AND cm.mnc = 1
              AND cm.cell_type = %s
              AND fbm.band_name = %s
              AND cm.is_shared = true
        ) u ON cm.cell_id = u.cell_id
        ORDER BY ratio ASC;
    """

    with connection.cursor() as cursor:
        cursor.execute(sql, [
            band, month, location_value, cell_type, band,
            month, location_value, cell_type, band
        ])
        rows = cursor.fetchall()

    if not rows:
        return JsonResponse({'error': '无共享小区数据'}, status=404)

    cell_ids = [str(row[0]) for row in rows]
    telecom = [row[1] for row in rows]
    unicom = [row[2] for row in rows]
    ratios = [row[3] for row in rows]

    DOMINANT_RATIO_HIGH = getattr(settings, 'SHARE_DOMINANT_HIGH', 10.0)
    DOMINANT_RATIO_LOW = getattr(settings, 'SHARE_DOMINANT_LOW', 0.3)

    unicom_dominant = 0
    balanced = 0
    telecom_dominant = 0

    if band == '800M':
        for r in ratios:
            if r > DOMINANT_RATIO_HIGH:
                unicom_dominant += 1
            elif r < DOMINANT_RATIO_LOW:
                telecom_dominant += 1
            else:
                balanced += 1
    else:  # 900M
        for r in ratios:
            if r > DOMINANT_RATIO_HIGH:
                telecom_dominant += 1
            elif r < DOMINANT_RATIO_LOW:
                unicom_dominant += 1
            else:
                balanced += 1

    data = {
        'cell_ids': cell_ids,
        'telecom': telecom,
        'unicom': unicom,
        'ratios': ratios,
        'stats': {
            'unicom_dominant': unicom_dominant,
            'balanced': balanced,
            'telecom_dominant': telecom_dominant,
        }
    }
    return JsonResponse(data)



@require_GET
def province_band_share_summary(request):
    month = request.GET.get('month')
    network = request.GET.get('network')
    if not all([month, network]):
        return JsonResponse({'error': '缺少必要参数'}, status=400)

    cell_type = '4' if network == '4G' else '5'

    # 800M 查询（物理共享）
    sql_800 = """
        WITH telecom AS (
            SELECT cell_id, num_all
            FROM gis.cell_measurements_new cm
            LEFT JOIN gis.frequency_band_mapping fbm ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
            WHERE cm.pt_month = %s
              AND cm.mnc = 11
              AND cm.cell_type = %s
              AND fbm.band_name = '800M'
              AND cm.is_shared = true
        ),
        unicom AS (
            SELECT cell_id, num_all
            FROM gis.cell_measurements_new cm
            LEFT JOIN gis.frequency_band_mapping fbm ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
            WHERE cm.pt_month = %s
              AND cm.mnc = 1
              AND cm.cell_type = %s
              AND fbm.band_name = '800M'
              AND cm.is_shared = true
        )
        SELECT t.cell_id, t.num_all AS telecom_num, u.num_all AS unicom_num
        FROM telecom t
        JOIN unicom u ON t.cell_id = u.cell_id
    """

    # 900M 查询（物理共享）
    sql_900 = """
        WITH telecom AS (
            SELECT cell_id, num_all
            FROM gis.cell_measurements_new cm
            LEFT JOIN gis.frequency_band_mapping fbm ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
            WHERE cm.pt_month = %s
              AND cm.mnc = 11
              AND cm.cell_type = %s
              AND fbm.band_name = '900M'
              AND cm.is_shared = true
        ),
        unicom AS (
            SELECT cell_id, num_all
            FROM gis.cell_measurements_new cm
            LEFT JOIN gis.frequency_band_mapping fbm ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
            WHERE cm.pt_month = %s
              AND cm.mnc = 1
              AND cm.cell_type = %s
              AND fbm.band_name = '900M'
              AND cm.is_shared = true
        )
        SELECT t.cell_id, t.num_all AS telecom_num, u.num_all AS unicom_num
        FROM telecom t
        JOIN unicom u ON t.cell_id = u.cell_id
    """

    with connection.cursor() as cursor:
        cursor.execute(sql_800, [month, cell_type, month, cell_type])
        rows_800 = cursor.fetchall()
        cursor.execute(sql_900, [month, cell_type, month, cell_type])
        rows_900 = cursor.fetchall()

    DOMINANT_RATIO_HIGH = getattr(settings, 'SHARE_DOMINANT_HIGH', 10.0)
    DOMINANT_RATIO_LOW = getattr(settings, 'SHARE_DOMINANT_LOW', 0.3)

    def calc_stats(rows, band):
        stats = {'total': len(rows), 'unicom_dominant': 0, 'balanced': 0, 'telecom_dominant': 0}
        if band == '800M':
            for t_num, u_num in [(r[1], r[2]) for r in rows]:
                ratio = u_num / t_num if t_num else 0
                if ratio > DOMINANT_RATIO_HIGH:
                    stats['unicom_dominant'] += 1
                elif ratio < DOMINANT_RATIO_LOW:
                    stats['telecom_dominant'] += 1
                else:
                    stats['balanced'] += 1
        else:  # 900M
            for t_num, u_num in [(r[1], r[2]) for r in rows]:
                ratio = t_num / u_num if u_num else 0
                if ratio > DOMINANT_RATIO_HIGH:
                    stats['telecom_dominant'] += 1
                elif ratio < DOMINANT_RATIO_LOW:
                    stats['unicom_dominant'] += 1
                else:
                    stats['balanced'] += 1
        return stats

    stats_800 = calc_stats(rows_800, '800M')
    stats_900 = calc_stats(rows_900, '900M')

    return JsonResponse({
        '800M': stats_800,
        '900M': stats_900
    })

@require_GET
def new_cells(request):
    """
    返回本月新增小区（相比上月）的 GeoJSON 或计数。
    参数：
        month: 当前月份 YYYYMM
        qufen_id: 区县ID（可选）
        operators: 逗号分隔的运营商代码 (0,1,11)
        networks: 逗号分隔的网络制式 (4,5)
        bands: 逗号分隔的频段名称
        count: 如果为 '1'，则只返回计数，否则返回 GeoJSON
    """
    month = request.GET.get('month')
    qufen_id = request.GET.get('qufen_id')
    operators_str = request.GET.get('operators')
    networks_str = request.GET.get('networks')
    bands_str = request.GET.get('bands')
    count_only = request.GET.get('count') == '1'

    if not month or not qufen_id:
        return JsonResponse({'error': '缺少 month 或 qufen_id 参数'}, status=400)

    # 计算上月月份
    try:
        current_month = int(month)
        year = current_month // 100
        month_num = current_month % 100
        if month_num == 1:
            prev_month = (year - 1) * 100 + 12
        else:
            prev_month = current_month - 1
    except ValueError:
        return JsonResponse({'error': '月份格式错误'}, status=400)

    # 构建查询条件
    def build_filters(month_val, qufen_val):
        filters = [f"pt_month = %s", f"qufen_id = %s"]
        params = [month_val, qufen_val]
        if operators_str:
            ops = [int(x) for x in operators_str.split(',') if x]
            if ops:
                filters.append(f"mnc IN ({','.join(['%s']*len(ops))})")
                params.extend(ops)
        if networks_str:
            nets = [x for x in networks_str.split(',') if x]
            if nets:
                filters.append(f"cell_type IN ({','.join(['%s']*len(nets))})")
                params.extend(nets)
        if bands_str:
            bands = [x for x in bands_str.split(',') if x]
            if bands:
                # 需要关联频段映射表获取 band_name，但这里直接使用 band_name 过滤，需要确保 base 中有 band_name
                # 为简化，我们直接在 SQL 中关联频段映射表
                # 但为了复用，先保留，后面在 SQL 中处理
                pass
        return filters, params

    # 由于需要关联频段映射表，这里使用原生 SQL
    sql = """
        WITH base AS (
            SELECT 
                cm.*,
                fbm.band_name
            FROM gis.cell_measurements_new cm
            LEFT JOIN gis.frequency_band_mapping fbm 
                ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
            WHERE cm.pt_month = %s AND cm.qufen_id = %s
    """
    params = [month, qufen_id]

    # 添加其他筛选条件
    if operators_str:
        ops = [int(x) for x in operators_str.split(',') if x]
        if ops:
            placeholders = ','.join(['%s'] * len(ops))
            sql += f" AND cm.mnc IN ({placeholders})"
            params.extend(ops)
    if networks_str:
        nets = [x for x in networks_str.split(',') if x]
        if nets:
            placeholders = ','.join(['%s'] * len(nets))
            sql += f" AND cm.cell_type IN ({placeholders})"
            params.extend(nets)
    if bands_str:
        bands = [x for x in bands_str.split(',') if x]
        if bands:
            placeholders = ','.join(['%s'] * len(bands))
            sql += f" AND fbm.band_name IN ({placeholders})"
            params.extend(bands)

    sql += " ) SELECT cell_id, enb_id, mnc, cell_type, band_name, geom FROM base"

    # 执行查询当前月份的小区
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        current_rows = cursor.fetchall()

    # 查询上月的小区（仅需要 cell_id, enb_id, cell_type, band_name 用于判断是否存在）
    # 构建上月查询，但只取关键字段
    sql_prev = sql.replace("cm.pt_month = %s AND cm.qufen_id = %s", f"cm.pt_month = %s AND cm.qufen_id = %s")
    # 重新构建参数，将月份改为 prev_month
    prev_params = [prev_month, qufen_id]
    if operators_str:
        ops = [int(x) for x in operators_str.split(',') if x]
        if ops:
            prev_params.extend(ops)
    if networks_str:
        nets = [x for x in networks_str.split(',') if x]
        if nets:
            prev_params.extend(nets)
    if bands_str:
        bands = [x for x in bands_str.split(',') if x]
        if bands:
            prev_params.extend(bands)

    sql_prev = "WITH base AS (SELECT cm.cell_id, cm.enb_id, cm.cell_type, fbm.band_name FROM gis.cell_measurements_new cm LEFT JOIN gis.frequency_band_mapping fbm ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type WHERE cm.pt_month = %s AND cm.qufen_id = %s"
    # 添加筛选条件（同上）
    if operators_str:
        ops = [int(x) for x in operators_str.split(',') if x]
        if ops:
            placeholders = ','.join(['%s'] * len(ops))
            sql_prev += f" AND cm.mnc IN ({placeholders})"
    if networks_str:
        nets = [x for x in networks_str.split(',') if x]
        if nets:
            placeholders = ','.join(['%s'] * len(nets))
            sql_prev += f" AND cm.cell_type IN ({placeholders})"
    if bands_str:
        bands = [x for x in bands_str.split(',') if x]
        if bands:
            placeholders = ','.join(['%s'] * len(bands))
            sql_prev += f" AND fbm.band_name IN ({placeholders})"
    sql_prev += ") SELECT cell_id, enb_id, cell_type, band_name FROM base"

    with connection.cursor() as cursor_prev:
        cursor_prev.execute(sql_prev, prev_params)
        prev_rows = cursor_prev.fetchall()
        prev_set = set((row[0], row[1], row[2], row[3]) for row in prev_rows)

    # 找出当前月份中不在上月的记录
    new_cells = []
    for row in current_rows:
        cell_id, enb_id, mnc, cell_type, band_name, geom_wkt = row
        key = (cell_id, enb_id, cell_type, band_name)
        if key not in prev_set:
            new_cells.append((cell_id, enb_id, mnc, cell_type, band_name, geom_wkt))

    if count_only:
        return JsonResponse({'count': len(new_cells)})
    else:
        # 构建 GeoJSON
        features = []
        for cell in new_cells:
            cell_id, enb_id, mnc, cell_type, band_name, geom_wkt = cell
            # 将 WKT 转换为 GeoJSON
            if geom_wkt:
                geom = GEOSGeometry(geom_wkt) if isinstance(geom_wkt, str) else geom_wkt
                geom_json = json.loads(geom.geojson) if geom else None
            else:
                geom_json = None
            features.append({
                'type': 'Feature',
                'geometry': geom_json,
                'properties': {
                    'cell_id': cell_id,
                    'enb_id': enb_id,
                    'mnc': mnc,
                    'cell_type': cell_type,
                    'band_name': band_name,
                }
            })
        geojson = {'type': 'FeatureCollection', 'features': features}
        return JsonResponse(geojson)





@require_GET
def geoserver_proxy(request, path):
    """
    代理 GeoServer 请求，解决 CORS 问题
    """
    geoserver_url = f'http://localhost:8080/geoserver/{path}'
    try:
        resp = requests.get(geoserver_url, params=request.GET, stream=True)
        django_response = HttpResponse(
            content=resp.raw,
            status=resp.status_code,
            content_type=resp.headers.get('Content-Type', 'application/octet-stream')
        )
        django_response['Access-Control-Allow-Origin'] = '*'
        return django_response
    except requests.exceptions.RequestException as e:
        return HttpResponseBadRequest(f'Proxy error: {e}')

@require_GET
def qufen_id_by_name(request):
    name = request.GET.get('name')
    if not name:
        return JsonResponse({'error': '缺少 name 参数'}, status=400)
    try:
        qufen = GisQufen.objects.filter(county__icontains=name).first()
        if qufen:
            return JsonResponse({'id': qufen.id})
        else:
            return JsonResponse({'error': '未找到区县'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def qufen_name(request):
    qufen_id = request.GET.get('id')
    if not qufen_id:
        return JsonResponse({'error': '缺少 id 参数'}, status=400)
    try:
        qufen = GisQufen.objects.get(id=qufen_id)
        return JsonResponse({'name': qufen.county})
    except GisQufen.DoesNotExist:
        return JsonResponse({'error': '未找到区县'}, status=404)

def qufen_info(request):
    """根据区县 ID 返回区县信息及所属城市"""
    qufen_id = request.GET.get('id')
    if not qufen_id:
        return JsonResponse({'error': 'id required'}, status=400)

    try:
        qufen = GisQufen.objects.get(id=qufen_id)
    except GisQufen.DoesNotExist:
        return JsonResponse({'error': 'not found'}, status=404)

    # 直接使用 qufen.city 字段（城市名称，如“十堰”）
    city_name = qufen.city
    # 从 CityRegionMapping 中查找对应的城市代码
    # 注意：城市名称可能带“市”后缀，如“十堰市”，而 qufen.city 是“十堰”，需要灵活匹配
    city = CityRegionMapping.objects.filter(city_name__icontains=city_name).first()
    if not city:
        # 尝试去除“市”后缀再匹配（例如“十堰市” → “十堰”）
        clean_name = city_name.replace('市', '').replace('州', '')
        if clean_name != city_name:
            city = CityRegionMapping.objects.filter(city_name__icontains=clean_name).first()
    if not city:
        # 如果仍找不到，尝试从城市名称中提取（如“十堰”可能直接匹配“十堰市”）
        city = CityRegionMapping.objects.filter(city_name__startswith=city_name).first()
        if not city:
            city = CityRegionMapping.objects.filter(city_name__endswith=city_name).first()

    if city:
        # 去除城市名称后缀，与前端 citySource 中的名称保持一致
        clean_city_name = city.city_name.replace('市', '').replace('州', '')
        return JsonResponse({
            'id': qufen.id,
            'name': qufen.county,
            'city_code': city.city_code,
            'city_name': clean_city_name
        })
    else:
        # 找不到城市时返回空，前端会降级跳转
        return JsonResponse({
            'id': qufen.id,
            'name': qufen.county,
            'city_code': None,
            'city_name': None
        })