import pandas as pd
from django.core.management.base import BaseCommand
from gis_app.models import FrequencyBandMapping

class Command(BaseCommand):
    help = '从 Excel 导入 earfcn 映射表，支持中文高中低频分类'

    def add_arguments(self, parser):
        parser.add_argument('file_path', type=str, help='Excel 文件路径')

    def handle(self, *args, **options):
        file_path = options['file_path']
        self.stdout.write(f'正在读取文件: {file_path}')

        try:
            df = pd.read_excel(file_path, engine='openpyxl')
        except Exception as e:
            self.stderr.write(f'读取失败: {e}')
            return

        # 根据实际列名调整，这里假设列名为“高中低频段”
        required_cols = ['earfcn', 'cell_type', '频段名称', '高中低频段']
        for col in required_cols:
            if col not in df.columns:
                self.stderr.write(f'缺少必需列: {col}')
                return

        # 中文到英文的映射
        chinese_to_english = {
            '低频': 'low',
            '中频': 'mid',
            '高频': 'high',
            '未知': 'unknown'
        }

        created = 0
        updated = 0
        errors = 0

        for idx, row in df.iterrows():
            try:
                earfcn = int(row['earfcn'])
                cell_type = str(row['cell_type']).strip()
                band_name = str(row['频段名称']).strip()
                chinese_val = str(row['高中低频段']).strip()

                # 映射为英文，如果不在映射表中则设为 unknown
                freq_range = chinese_to_english.get(chinese_val, 'unknown')
                if chinese_val not in chinese_to_english:
                    self.stderr.write(
                        f'第 {idx+2} 行高中低频段值 "{chinese_val}" 无法识别，已设为 unknown'
                    )

                obj, created_flag = FrequencyBandMapping.objects.update_or_create(
                    earfcn=earfcn,
                    cell_type=cell_type,
                    defaults={
                        'band_name': band_name,
                        'frequency_range': freq_range,
                    }
                )
                if created_flag:
                    created += 1
                else:
                    updated += 1
            except Exception as e:
                self.stderr.write(f'第 {idx+2} 行处理失败: {e}')
                errors += 1

        self.stdout.write(self.style.SUCCESS(
            f'导入完成！新建: {created}, 更新: {updated}, 错误: {errors}'
        ))