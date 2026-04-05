import os
import zipfile
import csv
import io
import logging
from datetime import datetime
from django.core.management.base import BaseCommand
from django.db import connection, transaction

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Import cell measurement data from ZIP files into cell_measurements_new table'

    def add_arguments(self, parser):
        parser.add_argument('root_dir', type=str, help='Root directory containing city folders (e.g., data/hubei)')
        parser.add_argument('--batch-size', type=int, default=5000, help='Batch size for bulk insert')
        parser.add_argument('--encoding', type=str, default='gbk', help='Encoding of CSV files (default: gbk)')
        parser.add_argument('--create-missing-partitions', action='store_true',
                            help='Automatically create partitions for missing months')

    def handle(self, *args, **options):
        root = options['root_dir']
        batch_size = options['batch_size']
        encoding = options['encoding']
        create_partitions = options['create_missing_partitions']

        if not os.path.isdir(root):
            self.stderr.write(f"Error: {root} is not a directory")
            return

        total_inserted = 0
        total_skipped = 0
        total_files = 0

        for city_name in os.listdir(root):
            city_path = os.path.join(root, city_name)
            if not os.path.isdir(city_path):
                continue

            for month_dir in os.listdir(city_path):
                month_path = os.path.join(city_path, month_dir)
                if not os.path.isdir(month_path):
                    continue

                for file in os.listdir(month_path):
                    if not file.endswith('.zip'):
                        continue
                    zip_path = os.path.join(month_path, file)
                    self.stdout.write(f"Processing {file} ...")
                    total_files += 1

                    base = file.replace('.csv.zip', '')
                    parts = base.split('_')
                    city_code_from_file = parts[-2] if len(parts) >= 2 else None
                    month_from_file = parts[-1] if len(parts) >= 1 else None

                    inserted, skipped = self.process_zip(
                        zip_path, city_code_from_file, month_from_file,
                        batch_size, encoding, create_partitions
                    )
                    total_inserted += inserted
                    total_skipped += skipped
                    self.stdout.write(f"Inserted {inserted}, skipped {skipped} from {file}")

        self.stdout.write(self.style.SUCCESS(
            f"Done. Processed {total_files} files, inserted {total_inserted}, skipped {total_skipped}"
        ))

    def ensure_partition(self, month):
        """确保指定月份的分区存在，如果不存在则创建（使用 cell_measurements_new_{month} 命名）"""
        if not month:
            return
        table_name = f"cell_measurements_new_{month}"
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 1 FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relname = %s AND n.nspname = 'gis'
            """, [table_name])
            if cursor.fetchone():
                return
            sql = f"""
                CREATE TABLE gis.{table_name} PARTITION OF gis.cell_measurements_new
                FOR VALUES FROM ({month}) TO ({month} + 1)
            """
            cursor.execute(sql)
            self.stdout.write(f"Created partition {table_name} for month {month}")

    def process_zip(self, zip_path, city_code_from_file, month_from_file, batch_size, encoding, create_partitions):
        file_name = os.path.basename(zip_path)
        file_size = os.path.getsize(zip_path)

        log_id = self.insert_log_start(file_name, zip_path, file_size, city_code_from_file, month_from_file)

        inserted = 0
        skipped = 0
        field_names = None
        try:
            with zipfile.ZipFile(zip_path, 'r') as zf:
                csv_files = [n for n in zf.namelist() if n.endswith('.csv')]
                if not csv_files:
                    raise Exception("No CSV file found in ZIP")
                csv_filename = csv_files[0]

                with zf.open(csv_filename) as f:
                    text_io = io.TextIOWrapper(f, encoding=encoding)
                    reader = csv.DictReader(text_io)
                    field_names = ','.join(reader.fieldnames) if reader.fieldnames else ''

                    rows = []
                    for row_num, row in enumerate(reader, start=1):
                        if not any(row.values()):
                            continue

                        try:
                            data = self.row_to_dict(row, month_from_file)
                            if not data.get('pt_month'):
                                raise ValueError("Missing pt_month after processing")

                            if create_partitions:
                                self.ensure_partition(data['pt_month'])

                            rows.append(data)

                            if len(rows) >= batch_size:
                                batch_inserted = self.bulk_insert(rows)
                                inserted += batch_inserted if batch_inserted is not None else 0
                                rows = []
                        except Exception as e:
                            skipped += 1
                            logger.warning(f"Row {row_num} skipped: {e}")

                    if rows:
                        batch_inserted = self.bulk_insert(rows)
                        inserted += batch_inserted if batch_inserted is not None else 0

            self.update_log_success(log_id, inserted, field_names)
            return inserted, skipped

        except Exception as e:
            logger.error(f"Failed to process {zip_path}: {e}")
            self.update_log_failed(log_id, str(e))
            raise

    def row_to_dict(self, row, month_from_file):
        """将CSV行转换为字典，并进行类型转换。"""
        data = {}

        def to_int(val):
            if val is None or val == '':
                return None
            try:
                return int(float(val))
            except (ValueError, TypeError):
                return None

        def to_float(val):
            if val is None or val == '':
                return None
            try:
                return float(val)
            except (ValueError, TypeError):
                return None

        data['cell_id'] = row.get('cell_id', '')
        data['cell_type'] = row.get('cell_type', '')
        data['mnc'] = to_int(row.get('mnc'))
        data['enb_id'] = to_int(row.get('enb_id'))
        data['pci'] = to_int(row.get('pci'))
        data['tac'] = to_int(row.get('tac'))
        data['earfcn'] = to_int(row.get('earfcn'))
        data['city_id'] = to_int(row.get('city_id'))
        data['lon'] = to_float(row.get('lon'))
        data['lat'] = to_float(row.get('lat'))
        data['rsrp_avg'] = to_float(row.get('rsrp_avg'))
        data['sinr_avg'] = to_float(row.get('sinr_avg'))

        # 各种RSRP区间计数，默认0
        for field in ['rsrp_greater_than_40', 'rsrp_40', 'rsrp_39', 'rsrp_38', 'rsrp_37', 'rsrp_36',
                      'rsrp_35', 'rsrp_34', 'rsrp_33', 'rsrp_32', 'rsrp_31', 'rsrp_30', 'rsrp_29',
                      'rsrp_28', 'rsrp_27', 'rsrp_26', 'rsrp_25', 'rsrp_24', 'rsrp_23', 'rsrp_22',
                      'rsrp_21', 'rsrp_20', 'rsrp_less_than_20', 'num_poor_quality', 'num_all']:
            data[field] = to_int(row.get(field)) or 0

        pt_month = to_int(row.get('pt_month'))
        if pt_month is None and month_from_file:
            pt_month = to_int(month_from_file)
        data['pt_month'] = pt_month

        return data

    def insert_log_start(self, file_name, file_path, file_size, city_code, month):
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO gis.data_file_import_log
                (file_name, file_path, file_size_bytes, city_code, pt_month, import_status, created_at)
                VALUES (%s, %s, %s, %s, %s, 'processing', %s)
                RETURNING id
            """, (file_name, file_path, file_size, city_code, month, datetime.now()))
            return cursor.fetchone()[0]

    def update_log_success(self, log_id, record_count, field_names):
        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE gis.data_file_import_log
                SET record_count = %s, field_names = %s, import_status = 'success', imported_at = %s
                WHERE id = %s
            """, (record_count, field_names, datetime.now(), log_id))

    def update_log_failed(self, log_id, error_msg):
        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE gis.data_file_import_log
                SET import_status = 'failed', error_message = %s, imported_at = %s
                WHERE id = %s
            """, (error_msg, datetime.now(), log_id))

    @transaction.atomic
    def bulk_insert(self, rows):
        if not rows:
            return 0

        all_columns = [
            'cell_id', 'cell_type', 'mnc', 'enb_id', 'lon', 'lat', 'pci', 'tac', 'earfcn',
            'rsrp_greater_than_40', 'rsrp_40', 'rsrp_39', 'rsrp_38', 'rsrp_37', 'rsrp_36',
            'rsrp_35', 'rsrp_34', 'rsrp_33', 'rsrp_32', 'rsrp_31', 'rsrp_30', 'rsrp_29',
            'rsrp_28', 'rsrp_27', 'rsrp_26', 'rsrp_25', 'rsrp_24', 'rsrp_23', 'rsrp_22',
            'rsrp_21', 'rsrp_20', 'rsrp_less_than_20', 'num_poor_quality', 'num_all',
            'rsrp_avg', 'sinr_avg', 'city_id', 'pt_month', 'geom'
        ]

        values_list = []
        params = []
        for row in rows:
            row_values = []
            for col in all_columns:
                if col == 'geom':
                    continue
                row_values.append(row.get(col))
            lon = row.get('lon')
            lat = row.get('lat')
            row_values.append(lon)
            row_values.append(lat)
            placeholders = '(' + ', '.join(['%s'] * (len(all_columns) - 1)) + ', ST_SetSRID(ST_MakePoint(%s, %s), 4326))'
            values_list.append(placeholders)
            params.extend(row_values)

        columns_sql = ', '.join(all_columns)
        sql = f"INSERT INTO gis.cell_measurements_new ({columns_sql}) VALUES {', '.join(values_list)}"

        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
            return len(rows)
        except Exception as e:
            self.stderr.write(f"Bulk insert error: {e}")
            return 0