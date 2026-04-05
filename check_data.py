import os
import sys
import pandas as pd

# 设置 Django 环境
sys.path.append('/home/erdong/projects/songguo_fenxi')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'songguo_backend.settings')
import django
django.setup()

from gis_app.models import CellMeasurements

def check_csv(csv_path):
    try:
        df = pd.read_csv(csv_path, encoding='utf-8')
    except UnicodeDecodeError:
        df = pd.read_csv(csv_path, encoding='gbk')
    print("CSV列名:", df.columns.tolist())
    print("CSV行数:", len(df))
    print("前5行数据:\n", df.head())
    
    missing_summary = df.isnull().sum()
    print("缺失值统计:\n", missing_summary[missing_summary > 0])
    
    # 根据实际列名调整
    expected_cols = ['cell_id', 'enb_id', 'mnc', 'cell_type', 'lon', 'lat']
    for col in expected_cols:
        if col in df.columns:
            missing = df[col].isnull().sum()
            print(f"字段 {col} 缺失数: {missing}")
        else:
            print(f"字段 {col} 不存在")
    
    if 'cell_id' in df.columns:
        csv_cell_ids = set(df['cell_id'].dropna().astype(str))
        db_cell_ids = set(CellMeasurements.objects.filter(pt_month=202602).values_list('cell_id', flat=True))
        missing_in_db = csv_cell_ids - db_cell_ids
        print(f"CSV中有但数据库中无的 cell_id 数量: {len(missing_in_db)}")
        if len(missing_in_db) < 20:
            print("示例:", list(missing_in_db)[:10])

if __name__ == '__main__':
    csv_path = '/mnt/c/Users/13707/Desktop/编程资料/松果分析/十堰市数据-新出.csv'
    check_csv(csv_path)