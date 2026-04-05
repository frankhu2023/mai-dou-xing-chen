from django.db import migrations

class Migration(migrations.Migration):
   # dependencies = []

    operations = [
        migrations.RunSQL("""
            -- 创建分区主表
            CREATE TABLE IF NOT EXISTS gis.cell_measurements_nes (
                id BIGSERIAL,
                cell_id VARCHAR(50) NOT NULL,
                mnc INTEGER NOT NULL,
                lon FLOAT,
                lat FLOAT,
                geom geometry(Point, 4326),
                rsrp_avg FLOAT,
                pt_month INTEGER NOT NULL,
                city_code VARCHAR(10),
                created_at TIMESTAMP DEFAULT NOW()
            ) PARTITION BY RANGE (pt_month);

            -- 创建初始分区（根据需要调整范围）
            CREATE TABLE IF NOT EXISTS gis.cell_measurements_202512 PARTITION OF gis.cell_measurements
            FOR VALUES FROM (202512) TO (202513);
            CREATE TABLE IF NOT EXISTS gis.cell_measurements_202601 PARTITION OF gis.cell_measurements
            FOR VALUES FROM (202601) TO (202602);
            CREATE TABLE IF NOT EXISTS gis.cell_measurements_202602 PARTITION OF gis.cell_measurements
            FOR VALUES FROM (202602) TO (202603);

            -- 创建索引（在主表上创建会自动传播到分区）
            CREATE INDEX IF NOT EXISTS idx_cell_measurements_pt_month ON gis.cell_measurements (pt_month);
            CREATE INDEX IF NOT EXISTS idx_cell_measurements_mnc ON gis.cell_measurements (mnc);
            CREATE INDEX IF NOT EXISTS idx_cell_measurements_city ON gis.cell_measurements (city_code);
            CREATE INDEX IF NOT EXISTS idx_cell_measurements_geom ON gis.cell_measurements USING GIST (geom);
        """),
        migrations.RunSQL("""
            CREATE TABLE IF NOT EXISTS gis.data_file_import_log (
                id BIGSERIAL PRIMARY KEY,
                file_name VARCHAR(255) NOT NULL,
                file_path TEXT NOT NULL,
                file_size_bytes BIGINT,
                city_code VARCHAR(10),
                pt_month INTEGER,
                record_count INTEGER,
                field_names TEXT,
                import_status VARCHAR(20) DEFAULT 'pending',
                error_message TEXT,
                created_at TIMESTAMP DEFAULT NOW(),
                imported_at TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_file_log_month ON gis.data_file_import_log (pt_month);
            CREATE INDEX IF NOT EXISTS idx_file_log_city ON gis.data_file_import_log (city_code);
            CREATE INDEX IF NOT EXISTS idx_file_log_status ON gis.data_file_import_log (import_status);
        """),
    ]