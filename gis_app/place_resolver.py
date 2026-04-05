# gis_app/place_resolver.py
from .place_data import PROVINCE_MAP, CITY_MAP, COUNTY_MAP

def normalize_city_name(name):
    """标准化城市名称（去掉“市”、“州”后缀）用于匹配"""
    return name.replace('市', '').replace('州', '')

def normalize_county_name(name):
    """标准化区县名称（去掉“区”、“县”、“市”后缀）用于匹配"""
    return name.replace('区', '').replace('县', '').replace('市', '')

def resolve_place(place_name):
    """
    输入地名，返回 (level, code, city_code, display_name)
    level: 'province' / 'city' / 'county'
    code: 省级代码（"420000"）/ 城市代码（int）/ 区县ID（str）
    city_code: 城市代码（仅当 level 为 county 时有效，否则为 None）
    display_name: 用于显示的名称（原始名称）
    """
    # 1. 精确匹配省
    if place_name in PROVINCE_MAP:
        info = PROVINCE_MAP[place_name]
        return ('province', info['code'], None, info['name'])

    # 2. 精确匹配区县（原始名称）
    if place_name in COUNTY_MAP:
        info = COUNTY_MAP[place_name]
        return ('county', info['id'], info['city_code'], info['name'])

    # 3. 精确匹配城市（原始名称）
    if place_name in CITY_MAP:
        info = CITY_MAP[place_name]
        return ('city', info['code'], info['code'], info['name'])

    # 4. 模糊匹配：去除后缀后尝试匹配区县
    norm_county = normalize_county_name(place_name)
    if norm_county in COUNTY_MAP:
        info = COUNTY_MAP[norm_county]
        return ('county', info['id'], info['city_code'], info['name'])

    # 5. 模糊匹配：去除后缀后尝试匹配城市
    norm_city = normalize_city_name(place_name)
    if norm_city in CITY_MAP:
        info = CITY_MAP[norm_city]
        return ('city', info['code'], info['code'], info['name'])

    # 6. 未找到
    return (None, None, None, None)