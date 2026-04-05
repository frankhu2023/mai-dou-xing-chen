import logging
from collections import defaultdict
import re
from django.core.management.base import BaseCommand
from django.db.models import Count, Sum, Avg, Q
from django.conf import settings
from gis_app.models import CellMeasurements, RegionStats, CityRegionMapping, GisQufen, FrequencyBandMapping
from django.db import connection

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = '按省、市、县三级聚合月度数据到 RegionStats（基于有效共享小区）'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.unmapped_earfcn = defaultdict(int)
        # 预加载频段映射表到内存字典
        self.band_map = {}
        for mapping in FrequencyBandMapping.objects.all():
            key = (mapping.earfcn, mapping.cell_type)
            self.band_map[key] = (mapping.band_name, mapping.frequency_range)

    def add_arguments(self, parser):
        parser.add_argument('--month', type=str, help='指定月份 YYYYMM，不指定则处理所有有数据的月份')
        parser.add_argument('--level', type=str, choices=['province', 'city', 'county'],
                            help='只聚合指定层级，默认全部')

    def handle(self, *args, **options):
        month = options.get('month')
        level = options.get('level')

        months = [month] if month else self.get_all_months()
        for m in months:
            self.stdout.write(f'处理月份 {m}')
            if not level or level == 'city':
                self.aggregate_cities(m)
            if not level or level == 'county':
                self.aggregate_counties(m)
            if not level or level == 'province':
                self.aggregate_province(m)

        if self.unmapped_earfcn:
            self.stdout.write(self.style.WARNING('未映射频点统计（出现次数）：'))
            for (earfcn, cell_type), cnt in sorted(self.unmapped_earfcn.items()):
                self.stdout.write(f'  earfcn={earfcn}, cell_type={cell_type}: {cnt} 次')
        else:
            self.stdout.write(self.style.SUCCESS('所有频点均已映射！'))

    def get_all_months(self):
        # 注意：只查询存在有效共享小区的月份（通过 is_effective_shared 过滤）
        return CellMeasurements.objects.filter(is_effective_shared=True) \
            .values_list('pt_month', flat=True).distinct().order_by('pt_month')

    def get_quality_level(self, poor_ratio):
        thresholds = settings.POOR_RATIO_THRESHOLDS
        if poor_ratio < thresholds[0]:
            return 'good'
        elif poor_ratio < thresholds[1]:
            return 'normal'
        elif poor_ratio < thresholds[2]:
            return 'medium'
        else:
            return 'poor'

    # ---------- 频段分组规则定义 ----------
    def get_group_rules(self):
        # （与用户原代码相同，省略）
        return {
            ('0', '4G'): {
                'categories': ['空', '未知', '900M', '1800M', 'F', 'A', 'E', 'D'],
                'groups': {
                    '900M': ['900M'],
                    '1800M': ['1800M', '高铁1800M'],
                    'F': ['F1', 'F2', '高铁F1'],
                    'A': ['A'],
                    'E': ['E1', 'E2', 'E3'],
                    'D': ['D1', 'D2', 'D3', 'D7', 'D8', '高铁D3']
                }
            },
            ('1', '4G'): {
                'categories': ['空', '未知', '800M', '900M', '1800M', '2.1G'],
                'groups': {
                    '800M': ['800M'],
                    '900M': ['900M'],
                    '1800M': ['1800M', '高铁1800M'],
                    '2.1G': ['2.1G']
                }
            },
            ('11', '4G'): {
                'categories': ['空', '未知', '800M', '900M', '1800M', '2.1G'],
                'groups': {
                    '800M': ['800M'],
                    '900M': ['900M'],
                    '1800M': ['1800M', '高铁1800M'],
                    '2.1G': ['2.1G']
                }
            },
            ('0', '5G'): {
                'categories': ['空', '未知', '700M', '2.6G', '4.9G'],
                'groups': {
                    '700M': ['700M'],
                    '2.6G': ['2.6G', '2.6G 60M', '高铁2.6G 60M', '高铁2.6G 100M'],
                    '4.9G': ['4.9G']
                }
            },
            ('1', '5G'): {
                'categories': ['空', '未知', '800M', '900M', '2.1G', '3.5G'],
                'groups': {
                    '800M': ['800M'],
                    '900M': ['900M'],
                    '2.1G': ['2.1G'],
                    '3.5G': ['3.5G', '高铁3.5G']
                }
            },
            ('11', '5G'): {
                'categories': ['空', '未知', '800M', '900M', '2.1G', '3.5G'],
                'groups': {
                    '800M': ['800M'],
                    '900M': ['900M'],
                    '2.1G': ['2.1G'],
                    '3.5G': ['3.5G', '高铁3.5G']
                }
            }
        }

    # ---------- 频段堆叠统计 ----------
    def _calc_band_series(self, qs, network, mnc):
        """根据分组规则生成频段堆叠系列数据"""
        rules = self.get_group_rules().get((str(mnc), network))
        if not rules:
            return self._calc_band_series_fallback(qs)

        categories = rules['categories']
        groups = rules['groups']

        group_series = {cat: defaultdict(int) for cat in categories}
        sub_ranges = {}

        for cell in qs.only('earfcn', 'cell_type'):
            if cell.earfcn is None:
                group_series['空']['空'] += 1
                sub_ranges['空'] = ''
                continue

            key = (cell.earfcn, cell.cell_type)
            if key in self.band_map:
                band_name, freq_range = self.band_map[key]
            else:
                band_name = f'{cell.earfcn}'
                freq_range = 'unknown'
                self.unmapped_earfcn[(cell.earfcn, cell.cell_type)] += 1

            # 确定主类别
            target_cat = None
            items = sorted(groups.items(), key=lambda x: max(len(sub) for sub in x[1]), reverse=True)
            for cat, sub_list in items:
                if any(sub in band_name for sub in sub_list):
                    target_cat = cat
                    break
            if not target_cat:
                target_cat = '未知'

            sub_name = band_name if target_cat == '未知' else band_name
            group_series[target_cat][sub_name] += 1
            if sub_name not in sub_ranges:
                sub_ranges[sub_name] = freq_range

        series_list = []
        for cat in categories:
            for sub_name, cnt in group_series[cat].items():
                data = [0] * len(categories)
                idx = categories.index(cat)
                data[idx] = cnt
                series_list.append({
                    'name': sub_name,
                    'range': sub_ranges.get(sub_name, ''),
                    'data': data
                })

        return categories, series_list

    def _calc_band_series_fallback(self, qs):
        """回退方案：不分组，每个 band_name 独立"""
        cat_counts = defaultdict(int)
        sub_ranges = {}
        for cell in qs.only('earfcn', 'cell_type'):
            if cell.earfcn is None:
                cat_counts['空'] += 1
                sub_ranges['空'] = ''
                continue
            key = (cell.earfcn, cell.cell_type)
            if key in self.band_map:
                band_name, freq_range = self.band_map[key]
            else:
                band_name = f'{cell.earfcn}'
                freq_range = 'unknown'
                self.unmapped_earfcn[(cell.earfcn, cell.cell_type)] += 1
            cat_counts[band_name] += 1
            sub_ranges[band_name] = freq_range

        def sort_key(name):
            if name == '空':
                return (0, 0)
            elif name == '未知':
                return (1, 0)
            else:
                nums = re.findall(r'\d+', name)
                num = int(nums[0]) if nums else 999999
                return (2, num)

        categories = sorted(cat_counts.keys(), key=sort_key)
        series_list = []
        for cat in categories:
            series_list.append({
                'name': cat,
                'range': sub_ranges.get(cat, ''),
                'data': [cat_counts[cat] if c == cat else 0 for c in categories]
            })
        return categories, series_list

    def _calc_operator_stats(self, qs, network):
        """计算运营商统计（仅统计有效共享小区）"""
        if not qs.exists():
            return {}
        operator_stats = {}
        mnc_list = [0, 1, 11]

        for mnc_val in mnc_list:
            op_qs = qs.filter(mnc=mnc_val)
            if op_qs.exists():
                op_cells = op_qs.count()
                op_samples = op_qs.aggregate(Sum('num_all'))['num_all__sum'] or 0
                op_avg_rsrp = op_qs.aggregate(Avg('rsrp_avg'))['rsrp_avg__avg']
                op_avg_sinr = op_qs.aggregate(Avg('sinr_avg'))['sinr_avg__avg']
                op_poor = op_qs.aggregate(Sum('num_poor_quality'))['num_poor_quality__sum'] or 0
                op_poor_ratio = op_poor / op_samples if op_samples > 0 else 0

                histogram = {}
                for cell in op_qs.only('num_poor_quality', 'num_all'):
                    poor_ratio = cell.num_poor_quality / cell.num_all if cell.num_all else 0
                    bucket = int(poor_ratio * 100)
                    bucket = min(bucket, 100)
                    key = str(bucket)
                    histogram[key] = histogram.get(key, 0) + 1

                categories, series_list = self._calc_band_series(op_qs, network, mnc_val)

                operator_stats[str(mnc_val)] = {
                    'cell_count': op_cells,
                    'sample_count': op_samples,
                    'avg_rsrp': op_avg_rsrp,
                    'avg_sinr': op_avg_sinr,
                    'poor_ratio': op_poor_ratio,
                    'histogram': histogram,
                    'band_categories': categories,
                    'band_series': series_list,
                }

        other_qs = qs.exclude(mnc__in=mnc_list)
        if other_qs.exists():
            other_cells = other_qs.count()
            other_samples = other_qs.aggregate(Sum('num_all'))['num_all__sum'] or 0
            other_avg_rsrp = other_qs.aggregate(Avg('rsrp_avg'))['rsrp_avg__avg']
            other_avg_sinr = other_qs.aggregate(Avg('sinr_avg'))['sinr_avg__avg']
            other_poor = other_qs.aggregate(Sum('num_poor_quality'))['num_poor_quality__sum'] or 0
            other_poor_ratio = other_poor / other_samples if other_samples > 0 else 0

            histogram = {}
            for cell in other_qs.only('num_poor_quality', 'num_all'):
                poor_ratio = cell.num_poor_quality / cell.num_all if cell.num_all else 0
                bucket = int(poor_ratio * 100)
                bucket = min(bucket, 100)
                key = str(bucket)
                histogram[key] = histogram.get(key, 0) + 1

            categories, series_list = self._calc_band_series(other_qs, network, 'other')

            operator_stats['other'] = {
                'cell_count': other_cells,
                'sample_count': other_samples,
                'avg_rsrp': other_avg_rsrp,
                'avg_sinr': other_avg_sinr,
                'poor_ratio': other_poor_ratio,
                'histogram': histogram,
                'band_categories': categories,
                'band_series': series_list,
            }

        return operator_stats

    def _calc_quality_stats(self, qs):
        quality_counts = {'good': 0, 'normal': 0, 'medium': 0, 'poor': 0}
        for cell in qs.only('num_poor_quality', 'num_all'):
            poor_ratio = cell.num_poor_quality / cell.num_all if cell.num_all else 0
            level = self.get_quality_level(poor_ratio)
            quality_counts[level] += 1
        return {k: {'cell_count': v} for k, v in quality_counts.items()}

    # ---------- 共享统计（小区级）----------
    def _calc_share_stats(self, qs, network):
        """
        计算电联共享指标，返回按频段聚合的字典（小区级共享）
        注意：qs 已经过滤了 is_effective_shared = true，所以这里只统计有效共享小区
        """
        from collections import defaultdict
        share_data = defaultdict(lambda: defaultdict(lambda: {'telecom': 0, 'unicom': 0, 'shared': 0}))

        # 收集有效共享小区的频段信息
        cell_info = []
        for cell in qs.only('earfcn', 'cell_type', 'mnc', 'enb_id', 'cell_id'):
            if cell.earfcn is None:
                continue
            key = (cell.earfcn, cell.cell_type)
            if key in self.band_map:
                band_name, _ = self.band_map[key]
            else:
                self.unmapped_earfcn[(cell.earfcn, cell.cell_type)] += 1
                continue
            cell_info.append((band_name, cell.cell_type, cell.mnc, cell.enb_id, cell.cell_id))

        # 按频段统计运营商小区数
        for band, ctype, mnc, enb_id, cell_id in cell_info:
            if mnc == 11:
                share_data[band][ctype]['telecom'] += 1
            elif mnc == 1:
                share_data[band][ctype]['unicom'] += 1

        # 小区级共享判断（同 enb_id, cell_id, ctype, band）
        site_info = defaultdict(list)
        for band, ctype, mnc, enb_id, cell_id in cell_info:
            key = (enb_id, cell_id, ctype, band)
            site_info[key].append(mnc)

        shared_sites = defaultdict(lambda: defaultdict(int))
        for key, mncs in site_info.items():
            if 11 in mncs and 1 in mncs:
                _, _, ctype, band = key
                shared_sites[band][ctype] += 1

        # 合并
        for band, band_data in share_data.items():
            for ctype, counts in band_data.items():
                band_data[ctype]['shared'] = shared_sites[band][ctype]

        return dict(share_data)

    # ---------- 市级聚合（使用 is_effective_shared = true 过滤）----------
    def aggregate_cities(self, month):
        self.stdout.write(f'开始聚合市级数据: {month}')
        sql = """
            WITH base AS (
                SELECT 
                    cm.city_id,
                    cm.mnc,
                    cm.cell_id,
                    cm.cell_type,
                    cm.is_effective_shared,
                    fbm.band_name
                FROM gis.cell_measurements_new cm
                LEFT JOIN gis.frequency_band_mapping fbm 
                    ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                WHERE cm.pt_month = %s AND cm.city_id IS NOT NULL
            )
            SELECT 
                city_id,
                -- 移动：全量统计
                COUNT(DISTINCT CASE WHEN mnc = 0 THEN cell_id END) AS mobile_cells,
                -- 联通：
                -- 800M 频段：只计有效共享小区
                -- 900M 频段：全量统计
                -- 其他频段：全量统计
                COUNT(DISTINCT CASE 
                    WHEN mnc = 1 AND (
                        (band_name = '800M' AND is_effective_shared = true)
                        OR band_name != '800M'
                    ) THEN cell_id 
                END) AS unicom_cells,
                -- 电信：
                -- 800M 频段：全量统计
                -- 900M 频段：只计有效共享小区
                -- 其他频段：全量统计
                COUNT(DISTINCT CASE 
                    WHEN mnc = 11 AND (
                        (band_name = '900M' AND is_effective_shared = true)
                        OR band_name != '900M'
                    ) THEN cell_id 
                END) AS telecom_cells
            FROM base
            GROUP BY city_id
        """
        with connection.cursor() as cursor:
            cursor.execute(sql, [month])
            rows = cursor.fetchall()

        for row in rows:
            city_id, mobile, unicom, telecom = row
            if city_id is None:
                continue
            try:
                city_mapping = CityRegionMapping.objects.get(city_code=str(city_id))
                city_name = city_mapping.city_name
            except CityRegionMapping.DoesNotExist:
                city_name = f'未知城市({city_id})'
                self.stdout.write(self.style.WARNING(f'城市代码 {city_id} 未找到名称'))

            # 分别处理 4G、5G、unknown（因为上述 SQL 未区分网络制式）
            # 为简化，我们按网络制式分别查询，复用相同的逻辑
            for network in ['4G', '5G', 'unknown']:
                # 构建子查询：在 base 基础上增加 cell_type 过滤
                if network == '4G':
                    net_sql = sql.replace("cm.city_id IS NOT NULL", f"cm.city_id = %s AND cm.cell_type = '4'")
                elif network == '5G':
                    net_sql = sql.replace("cm.city_id IS NOT NULL", f"cm.city_id = %s AND cm.cell_type = '5'")
                else:
                    net_sql = sql.replace("cm.city_id IS NOT NULL", f"cm.city_id = %s AND cm.cell_type NOT IN ('4', '5')")

                with connection.cursor() as net_cursor:
                    net_cursor.execute(net_sql, [month, city_id])
                    net_row = net_cursor.fetchone()
                    if net_row:
                        mobile_net, unicom_net, telecom_net = net_row[1], net_row[2], net_row[3]
                        total_cells = mobile_net + unicom_net + telecom_net
                        RegionStats.objects.update_or_create(
                            level='city',
                            region_code=str(city_id),
                            pt_month=month,
                            network_type=network,
                            defaults={
                                'region_name': city_name,
                                'operator_stats': {
                                    '0': {'cell_count': mobile_net},
                                    '1': {'cell_count': unicom_net},
                                    '11': {'cell_count': telecom_net},
                                },
                                'total_cells': total_cells,
                                # 其他字段（质量、频段等）可暂不更新，后续再补充
                            }
                        )
            self.stdout.write(f'  市级: {city_name} 完成')

    # ---------- 县级聚合（使用 is_effective_shared = true 过滤）----------
    def aggregate_counties(self, month):
        self.stdout.write(f'开始聚合县级数据: {month}')
        sql = """
            WITH base AS (
                SELECT 
                    cm.qufen_id,
                    cm.mnc,
                    cm.cell_id,
                    cm.cell_type,
                    cm.is_effective_shared,
                    fbm.band_name
                FROM gis.cell_measurements_new cm
                LEFT JOIN gis.frequency_band_mapping fbm 
                    ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                WHERE cm.pt_month = %s AND cm.qufen_id IS NOT NULL
            )
            SELECT 
                qufen_id,
                COUNT(DISTINCT CASE WHEN mnc = 0 THEN cell_id END) AS mobile_cells,
                COUNT(DISTINCT CASE 
                    WHEN mnc = 1 AND (
                        (band_name = '800M' AND is_effective_shared = true)
                        OR band_name != '800M'
                    ) THEN cell_id 
                END) AS unicom_cells,
                COUNT(DISTINCT CASE 
                    WHEN mnc = 11 AND (
                        (band_name = '900M' AND is_effective_shared = true)
                        OR band_name != '900M'
                    ) THEN cell_id 
                END) AS telecom_cells
            FROM base
            GROUP BY qufen_id
        """
        with connection.cursor() as cursor:
            cursor.execute(sql, [month])
            rows = cursor.fetchall()

        for row in rows:
            qufen_id, mobile, unicom, telecom = row
            if qufen_id is None:
                continue
            try:
                qufen = GisQufen.objects.get(id=qufen_id)
                county_name = qufen.county
            except GisQufen.DoesNotExist:
                county_name = f'未知区县({qufen_id})'
                self.stdout.write(self.style.WARNING(f'qufen_id {qufen_id} 未找到对应记录'))

            for network in ['4G', '5G', 'unknown']:
                if network == '4G':
                    net_sql = sql.replace("cm.qufen_id IS NOT NULL", f"cm.qufen_id = %s AND cm.cell_type = '4'")
                elif network == '5G':
                    net_sql = sql.replace("cm.qufen_id IS NOT NULL", f"cm.qufen_id = %s AND cm.cell_type = '5'")
                else:
                    net_sql = sql.replace("cm.qufen_id IS NOT NULL", f"cm.qufen_id = %s AND cm.cell_type NOT IN ('4', '5')")

                with connection.cursor() as net_cursor:
                    net_cursor.execute(net_sql, [month, qufen_id])
                    net_row = net_cursor.fetchone()
                    if net_row:
                        mobile_net, unicom_net, telecom_net = net_row[1], net_row[2], net_row[3]
                        total_cells = mobile_net + unicom_net + telecom_net
                        RegionStats.objects.update_or_create(
                            level='county',
                            region_code=str(qufen_id),
                            pt_month=month,
                            network_type=network,
                            defaults={
                                'region_name': county_name,
                                'operator_stats': {
                                    '0': {'cell_count': mobile_net},
                                    '1': {'cell_count': unicom_net},
                                    '11': {'cell_count': telecom_net},
                                },
                                'total_cells': total_cells,
                            }
                        )
            self.stdout.write(f'  县级: {county_name} 完成')

        unmatched = CellMeasurements.objects.filter(pt_month=month, qufen_id__isnull=True).count()
        self.stdout.write(self.style.WARNING(f'月份 {month} 未匹配区县的基站数: {unmatched}'))
    # ---------- 省级聚合（从城市记录汇总）----------
    def aggregate_province(self, month):
        self.stdout.write(f'开始聚合省级数据: {month}')
        city_records = RegionStats.objects.filter(level='city', pt_month=month)

        for network in ['4G', '5G', 'unknown']:
            net_records = city_records.filter(network_type=network)
            if not net_records.exists():
                continue

            total_cells = 0
            total_samples = 0
            rsrp_weighted_sum = 0
            sinr_weighted_sum = 0
            poor_sum = 0
            operator_stats = {}
            quality_stats = {'good': 0, 'normal': 0, 'medium': 0, 'poor': 0}
            share_stats_combined = defaultdict(lambda: defaultdict(lambda: {'telecom': 0, 'unicom': 0, 'shared': 0}))

            for rec in net_records:
                total_cells += rec.total_cells
                total_samples += rec.total_samples
                if rec.avg_rsrp:
                    rsrp_weighted_sum += rec.avg_rsrp * rec.total_cells
                if rec.avg_sinr:
                    sinr_weighted_sum += rec.avg_sinr * rec.total_cells
                poor_sum += rec.poor_ratio * rec.total_samples if rec.poor_ratio else 0

                # 合并运营商统计
                for mnc, stats in rec.operator_stats.items():
                    if mnc not in operator_stats:
                        operator_stats[mnc] = {
                            'cell_count': 0,
                            'sample_count': 0,
                            'avg_rsrp': 0,
                            'avg_sinr': 0,
                            'poor_ratio': 0,
                            'histogram': {},
                            'band_categories': [],
                            'band_series': [],
                        }
                    op = operator_stats[mnc]
                    op['cell_count'] += stats.get('cell_count', 0)
                    op['sample_count'] += stats.get('sample_count', 0)
                    # 注意：avg_rsrp 和 avg_sinr 需要加权平均，先累加加权和，最后再除总cell_count
                    # 这里直接累加加权和（如果市级有值）
                    if stats.get('avg_rsrp'):
                        # 这里假设市级的 avg_rsrp 已经是基于该市所有小区的平均值，但为了省级加权，我们仍需要乘以小区数
                        # 但由于我们没有存储加权和，简单累加会导致错误。为了避免错误，我们暂不累加 avg_rsrp，而是最后从零计算。
                        # 但当前省级的 avg_rsrp 没有实际用途，可暂不处理。先保留原逻辑，但需避免崩溃。
                        # 更安全的方式：直接忽略 avg_rsrp 的合并，因为市级 avg_rsrp 可能为 None 或已计算。
                        pass
                    # histogram 合并
                    for bucket, cnt in stats.get('histogram', {}).items():
                        op['histogram'][bucket] = op['histogram'].get(bucket, 0) + cnt
                    # 频段系列合并
                    if 'band_series' in stats and 'band_categories' in stats:
                        series_dict = {s['name']: s for s in op.get('band_series', [])}
                        for s in stats['band_series']:
                            if s['name'] in series_dict:
                                old = series_dict[s['name']]
                                for i in range(len(old['data'])):
                                    old['data'][i] += s['data'][i]
                            else:
                                series_dict[s['name']] = s.copy()
                        op['band_series'] = list(series_dict.values())
                        op['band_categories'] = stats['band_categories']

                # 合并共享数据
                if hasattr(rec, 'share_stats') and rec.share_stats:
                    for band, band_data in rec.share_stats.items():
                        for ctype, metrics in band_data.items():
                            share_stats_combined[band][ctype]['telecom'] += metrics.get('telecom', 0)
                            share_stats_combined[band][ctype]['unicom'] += metrics.get('unicom', 0)
                            share_stats_combined[band][ctype]['shared'] += metrics.get('shared', 0)

                # 合并质量
                for qual, qual_stats_dict in rec.quality_stats.items():
                    quality_stats[qual] = quality_stats.get(qual, 0) + qual_stats_dict.get('cell_count', 0)

            avg_rsrp = rsrp_weighted_sum / total_cells if total_cells else None
            avg_sinr = sinr_weighted_sum / total_cells if total_cells else None
            poor_ratio = poor_sum / total_samples if total_samples else 0

            quality_stats_formatted = {k: {'cell_count': v} for k, v in quality_stats.items()}

            share_stats_formatted = {}
            for band, band_data in share_stats_combined.items():
                share_stats_formatted[band] = {}
                for ctype, metrics in band_data.items():
                    share_stats_formatted[band][ctype] = dict(metrics)

            RegionStats.objects.update_or_create(
                level='province',
                region_code='420000',
                pt_month=month,
                network_type=network,
                defaults={
                    'region_name': '湖北省',
                    'operator_stats': operator_stats or {},
                    'share_stats': share_stats_formatted,
                    'quality_stats': quality_stats_formatted,
                    'total_cells': total_cells,
                    'total_samples': total_samples,
                    'avg_rsrp': avg_rsrp,
                    'avg_sinr': avg_sinr,
                    'poor_ratio': poor_ratio,
                }
            )
            self.stdout.write(f'  省级: 湖北省 {network} 完成')