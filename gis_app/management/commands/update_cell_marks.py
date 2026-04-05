import logging
from collections import defaultdict
from django.core.management.base import BaseCommand
from django.db import transaction
from gis_app.models import CellMeasurements, FrequencyBandMapping

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = '更新基站表的共享标记 is_shared'

    def add_arguments(self, parser):
        parser.add_argument('--month', type=str, help='指定月份 YYYYMM，不指定则处理所有有数据的月份')

    def handle(self, *args, **options):
        month = options.get('month')
        months = [month] if month else self.get_all_months()

        self.stdout.write('正在加载频段映射表...')
        self.band_map = {}
        for mapping in FrequencyBandMapping.objects.all():
            key = (mapping.earfcn, mapping.cell_type)
            self.band_map[key] = mapping.band_name
        self.stdout.write(self.style.SUCCESS(f'频段映射表加载完成，共 {len(self.band_map)} 条记录'))

        for m in months:
            self.stdout.write(self.style.WARNING(f'\n========== 处理月份 {m} =========='))
            self.update_shared_for_month(m)
            self.stdout.write(self.style.SUCCESS(f'月份 {m} 处理完成'))

    def get_all_months(self):
        months = CellMeasurements.objects.values_list('pt_month', flat=True).distinct().order_by('pt_month')
        return list(months)

    @transaction.atomic
    def update_shared_for_month(self, month):
        """更新 is_shared 字段（使用Python批量处理，无空间计算）"""
        self.stdout.write('1. 正在更新共享标记...')

        # 第一步：将该月份所有记录的 is_shared 重置为 False
        total_reset = CellMeasurements.objects.filter(pt_month=month).update(is_shared=False)
        self.stdout.write(f'   已重置 {total_reset} 条记录的共享标记')

        # 获取该月份有效数据（有earfcn且非空）
        qs = CellMeasurements.objects.filter(pt_month=month, earfcn__isnull=False).only(
            'id', 'earfcn', 'cell_type', 'mnc', 'enb_id', 'cell_id'
        )
        total_records = qs.count()
        self.stdout.write(f'   共有 {total_records} 条记录待处理（有频点）')

        # 收集有效数据
        cell_data = []
        missing_earfcn_set = set()
        for idx, cell in enumerate(qs.iterator()):
            if idx % 100000 == 0 and idx > 0:
                self.stdout.write(f'   已读取 {idx} 条记录...')
            key = (cell.earfcn, cell.cell_type)
            if key in self.band_map:
                band = self.band_map[key]
                # 关键修正：分组时加入 cell_type
                cell_data.append((cell.enb_id, cell.cell_id, cell.cell_type, band, cell.mnc, cell.id))
            else:
                missing_earfcn_set.add(key)

        if missing_earfcn_set:
            self.stdout.write(self.style.WARNING(
                f'   缺失频段映射的 (earfcn, cell_type): {missing_earfcn_set}'
            ))

        self.stdout.write(f'   有效数据（有频段映射）共 {len(cell_data)} 条')

        # 按 (enb_id, cell_id, cell_type, band) 分组
        group_mncs = defaultdict(set)
        group_ids = defaultdict(list)
        for enb_id, cell_id, cell_type, band, mnc, cid in cell_data:
            key = (enb_id, cell_id, cell_type, band)
            group_mncs[key].add(mnc)
            group_ids[key].append(cid)

        self.stdout.write(f'   共形成 {len(group_mncs)} 个分组')

        # 找出同时包含电信(11)和联通(1)的分组
        shared_ids = set()
        for idx, (key, mncs) in enumerate(group_mncs.items()):
            if idx % 100000 == 0 and idx > 0:
                self.stdout.write(f'   已处理 {idx} 个分组...')
            if 11 in mncs and 1 in mncs:
                shared_ids.update(group_ids[key])

        total_shared = len(shared_ids)
        self.stdout.write(f'   待标记的共享小区数：{total_shared}')

        if total_shared:
            id_list = list(shared_ids)
            batch_size = 1000
            updated = 0
            for i in range(0, len(id_list), batch_size):
                batch = id_list[i:i+batch_size]
                CellMeasurements.objects.filter(id__in=batch).update(is_shared=True)
                updated += len(batch)
                self.stdout.write(f'   已更新 {updated}/{total_shared} 条')
            self.stdout.write(self.style.SUCCESS(f'   共享标记更新完成，共 {total_shared} 个小区标记为共享'))
        else:
            self.stdout.write('   无共享小区')