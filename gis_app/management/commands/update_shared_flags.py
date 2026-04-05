import logging
from django.core.management.base import BaseCommand
from django.db import connection
from django.conf import settings

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Update is_shared and is_effective_shared flags for a given month (by city)'

    def add_arguments(self, parser):
        parser.add_argument('--month', type=str, help='Month in YYYYMM format', required=True)

    def handle(self, *args, **options):
        month = options['month']
        low = getattr(settings, 'SHARE_DOMINANT_LOW', 0.3)  # 有效共享阈值
        # high 仅用于图表分组，不用于过滤

        self.stdout.write(f"Processing month {month}")
        self.stdout.write(f"Effective sharing threshold: low={low} (ratio >= {low})")

        with connection.cursor() as cursor:
            # 获取该月份涉及的所有城市
            cursor.execute("SELECT DISTINCT city_id FROM gis.cell_measurements_new WHERE pt_month = %s", [month])
            cities = [row[0] for row in cursor.fetchall()]
            self.stdout.write(f"Found {len(cities)} cities with data for month {month}")

            total_reset = 0
            total_shared = 0
            total_effective = 0

            for city_id in cities:
                self.stdout.write(f"\n--- Processing city {city_id} ---")

                # 1. 重置该城市的 is_effective_shared
                cursor.execute("""
                    UPDATE gis.cell_measurements_new
                    SET is_effective_shared = false
                    WHERE pt_month = %s AND city_id = %s
                """, [month, city_id])
                cnt = cursor.rowcount
                total_reset += cnt
                self.stdout.write(f"  Reset {cnt} records")

                # 2. 计算 is_shared（物理共享）
                self.stdout.write("  Computing is_shared...")
                cursor.execute("""
                    WITH base AS (
                        SELECT cm.*, fbm.band_name
                        FROM gis.cell_measurements_new cm
                        LEFT JOIN gis.frequency_band_mapping fbm
                            ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                        WHERE cm.pt_month = %s AND cm.city_id = %s
                    ),
                    shared_pairs AS (
                        SELECT t.enb_id, t.cell_id, t.cell_type, t.band_name, t.pt_month
                        FROM base t
                        WHERE EXISTS (
                            SELECT 1 FROM base u
                            WHERE u.enb_id = t.enb_id AND u.cell_id = t.cell_id
                              AND u.cell_type = t.cell_type AND u.band_name = t.band_name
                              AND u.pt_month = t.pt_month AND u.mnc != t.mnc
                        )
                    )
                    UPDATE gis.cell_measurements_new cm
                    SET is_shared = true
                    FROM shared_pairs sp
                    WHERE cm.enb_id = sp.enb_id AND cm.cell_id = sp.cell_id
                      AND cm.cell_type = sp.cell_type AND cm.pt_month = sp.pt_month
                      AND cm.city_id = %s
                """, [month, city_id, city_id])
                cnt = cursor.rowcount
                total_shared += cnt
                self.stdout.write(f"  Updated is_shared for {cnt} records")

                # 3. 计算 is_effective_shared（基于比例 >= low）
                # 800M
                self.stdout.write("  Computing effective sharing for 800M...")
                cursor.execute("""
                    WITH base AS (
                        SELECT cm.*, fbm.band_name
                        FROM gis.cell_measurements_new cm
                        LEFT JOIN gis.frequency_band_mapping fbm
                            ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                        WHERE cm.pt_month = %s AND cm.city_id = %s
                    ),
                    telecom AS (
                        SELECT enb_id, cell_id, cell_type, pt_month, num_all
                        FROM base WHERE mnc = 11 AND band_name = '800M'
                    ),
                    unicom AS (
                        SELECT enb_id, cell_id, cell_type, pt_month, num_all
                        FROM base WHERE mnc = 1 AND band_name = '800M'
                    ),
                    valid_pairs AS (
                        SELECT t.enb_id, t.cell_id, t.cell_type, t.pt_month
                        FROM telecom t
                        JOIN unicom u ON t.enb_id = u.enb_id AND t.cell_id = u.cell_id
                            AND t.cell_type = u.cell_type AND t.pt_month = u.pt_month
                        WHERE (u.num_all::float / NULLIF(t.num_all, 0)) >= %s
                    )
                    UPDATE gis.cell_measurements_new cm
                    SET is_effective_shared = true
                    FROM valid_pairs vp
                    WHERE cm.enb_id = vp.enb_id AND cm.cell_id = vp.cell_id
                      AND cm.cell_type = vp.cell_type AND cm.pt_month = vp.pt_month
                      AND cm.city_id = %s
                      AND EXISTS (
                          SELECT 1 FROM gis.frequency_band_mapping fbm
                          WHERE cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                            AND fbm.band_name = '800M'
                      )
                """, [month, city_id, low, city_id])
                cnt = cursor.rowcount
                self.stdout.write(f"  Updated 800M effective for {cnt} records")

                # 900M
                self.stdout.write("  Computing effective sharing for 900M...")
                cursor.execute("""
                    WITH base AS (
                        SELECT cm.*, fbm.band_name
                        FROM gis.cell_measurements_new cm
                        LEFT JOIN gis.frequency_band_mapping fbm
                            ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                        WHERE cm.pt_month = %s AND cm.city_id = %s
                    ),
                    telecom AS (
                        SELECT enb_id, cell_id, cell_type, pt_month, num_all
                        FROM base WHERE mnc = 11 AND band_name = '900M'
                    ),
                    unicom AS (
                        SELECT enb_id, cell_id, cell_type, pt_month, num_all
                        FROM base WHERE mnc = 1 AND band_name = '900M'
                    ),
                    valid_pairs AS (
                        SELECT t.enb_id, t.cell_id, t.cell_type, t.pt_month
                        FROM telecom t
                        JOIN unicom u ON t.enb_id = u.enb_id AND t.cell_id = u.cell_id
                            AND t.cell_type = u.cell_type AND t.pt_month = u.pt_month
                        WHERE (t.num_all::float / NULLIF(u.num_all, 0)) >= %s
                    )
                    UPDATE gis.cell_measurements_new cm
                    SET is_effective_shared = true
                    FROM valid_pairs vp
                    WHERE cm.enb_id = vp.enb_id AND cm.cell_id = vp.cell_id
                      AND cm.cell_type = vp.cell_type AND cm.pt_month = vp.pt_month
                      AND cm.city_id = %s
                      AND EXISTS (
                          SELECT 1 FROM gis.frequency_band_mapping fbm
                          WHERE cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                            AND fbm.band_name = '900M'
                      )
                """, [month, city_id, low, city_id])
                cnt = cursor.rowcount
                self.stdout.write(f"  Updated 900M effective for {cnt} records")

                # 其他频段有效共享（物理共享即有效）
                self.stdout.write("  Computing other-band effective sharing...")
                cursor.execute("""
                    WITH base AS (
                        SELECT cm.*, fbm.band_name
                        FROM gis.cell_measurements_new cm
                        LEFT JOIN gis.frequency_band_mapping fbm
                            ON cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                        WHERE cm.pt_month = %s AND cm.city_id = %s
                    ),
                    shared_pairs AS (
                        SELECT t.enb_id, t.cell_id, t.cell_type, t.band_name, t.pt_month
                        FROM base t
                        WHERE t.band_name NOT IN ('800M', '900M')
                          AND EXISTS (
                              SELECT 1 FROM base u
                              WHERE u.enb_id = t.enb_id AND u.cell_id = t.cell_id
                                AND u.cell_type = t.cell_type AND u.band_name = t.band_name
                                AND u.pt_month = t.pt_month AND u.mnc != t.mnc
                          )
                    )
                    UPDATE gis.cell_measurements_new cm
                    SET is_effective_shared = true
                    FROM shared_pairs sp
                    WHERE cm.enb_id = sp.enb_id AND cm.cell_id = sp.cell_id
                      AND cm.cell_type = sp.cell_type AND cm.pt_month = sp.pt_month
                      AND cm.city_id = %s
                      AND EXISTS (
                          SELECT 1 FROM gis.frequency_band_mapping fbm
                          WHERE cm.earfcn = fbm.earfcn AND cm.cell_type = fbm.cell_type
                            AND fbm.band_name NOT IN ('800M', '900M')
                      )
                """, [month, city_id, city_id])
                cnt = cursor.rowcount
                self.stdout.write(f"  Updated other-band effective for {cnt} records")

                # 统计该城市最终有效共享数
                cursor.execute("""
                    SELECT COUNT(*) FROM gis.cell_measurements_new
                    WHERE pt_month = %s AND city_id = %s AND is_effective_shared = true
                """, [month, city_id])
                city_effective = cursor.fetchone()[0]
                total_effective += city_effective
                self.stdout.write(f"  City {city_id} effective shared total: {city_effective}")

            # 全局汇总
            self.stdout.write(self.style.SUCCESS(
                f"\n=== Summary for month {month} ===\n"
                f"Total reset: {total_reset}\n"
                f"Total is_shared: {total_shared}\n"
                f"Total effective: {total_effective}"
            ))

        self.stdout.write(self.style.SUCCESS(f"Finished processing month {month}"))