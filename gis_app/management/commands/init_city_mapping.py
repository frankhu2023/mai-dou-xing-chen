import logging
from django.core.management.base import BaseCommand
from gis_app.models import CityRegionMapping, Districtcounty  # 确保 Districtcounty 已导入

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = '初始化城市区域映射表（从 districtcounty 构建）'

    def handle(self, *args, **options):
        self.stdout.write('开始初始化城市区域映射...')

        # 清空现有数据（谨慎操作）
        CityRegionMapping.objects.all().delete()

        # 1. 插入普通地市（从 districtcounty 获取，排除特殊区域）
        special_codes = ['429004', '429005', '429006', '429021']  # 仙桃、潜江、天门、神农架
        qs = Districtcounty.objects.filter(province='湖北省').exclude(
            sqhdm__startswith='429'  # 先排除所有429开头，稍后手工添加特殊处理
        )
        # 实际上需要提取前6位作为 city_code，并取正确的 city_name
        # 由于 districtcounty 可能有多条相同前6位的记录（如多个区县），需要去重
        codes_added = set()
        for dc in qs:
            if dc.sqhdm and len(dc.sqhdm) >= 6:
                city_code = dc.sqhdm[:6]
                if city_code in codes_added:
                    continue
                # 确定城市名称：如果 city 是'省直辖县级行政区划'则用 name，否则用 city
                if dc.city == '省直辖县级行政区划':
                    city_name = dc.name
                else:
                    city_name = dc.city
                # 跳过特殊区域
                if city_code in special_codes:
                    continue
                CityRegionMapping.objects.create(
                    city_code=city_code,
                    city_name=city_name,
                    level='city',
                    parent_code=None,
                    gis_qufen_county=None
                )
                codes_added.add(city_code)
                self.stdout.write(f'添加地市: {city_code} {city_name}')

        # 2. 插入仙桃、潜江、天门（作为地市）
        city_data = [
            ('429004', '仙桃市'),
            ('429005', '潜江市'),
            ('429006', '天门市'),
        ]
        for code, name in city_data:
            CityRegionMapping.objects.create(
                city_code=code,
                city_name=name,
                level='city',
                parent_code=None,
                gis_qufen_county=None
            )
            self.stdout.write(f'添加地市: {code} {name}')

        # 3. 插入神农架林区（作为区县，归属十堰市 420300）
        # 需要确认十堰市代码，假设为 420300
        CityRegionMapping.objects.create(
            city_code='429021',
            city_name='神农架林区',
            level='county',
            parent_code='420300',
            gis_qufen_county='神农架林区'  # 如果 gis_qufen 中区县字段就是这个名字，保持不变
        )
        self.stdout.write('添加区县: 429021 神农架林区 (归属十堰)')

        self.stdout.write(self.style.SUCCESS('城市区域映射初始化完成！'))