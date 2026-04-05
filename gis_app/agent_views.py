import json
import logging
import hashlib
import base64
import time
import subprocess
import tempfile
import os
import requests
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.db import connection, models
from django.db.models import Sum, Q
from tencentcloud.common import credential
from tencentcloud.common.profile.client_profile import ClientProfile
from tencentcloud.common.profile.http_profile import HttpProfile
from tencentcloud.asr.v20190614 import asr_client, models

from .models import CellMeasurements, CityRegionMapping, GisQufen

import traceback  # 在文件顶部添加
from .place_resolver import resolve_place

logger = logging.getLogger(__name__)

# DeepSeek 配置
DEEPSEEK_API_KEY = getattr(settings, 'DEEPSEEK_API_KEY', '')
DEEPSEEK_ENDPOINT = 'https://api.deepseek.com/v1/chat/completions'

# ==================== 辅助函数 ====================



def get_current_month():
    """获取当前数据月份，可改为从请求参数或全局配置获取"""
    return '202602'

# ==================== 业务动作处理（支持上下文） ====================

def execute_query_stats(params, context):
    """执行统计查询，返回小区数或采样点总数（使用上下文默认值）"""
    # 从参数或上下文中获取值
    region = params.get('region') or context.get('regionName')
    operator = params.get('operator')
    network = params.get('network') or context.get('network')
    band = params.get('band')
    stat_type = params.get('stat_type', 'cell_count')
    month = get_current_month()

    if not region:
        return {'error': '未指定区域，请明确城市或区县名称'}

    # 获取区域代码
    city_id = get_code_by_region_name(region, 'city')
    if not city_id:
        county_id = get_code_by_region_name(region, 'county')
        if not county_id:
            return {'error': f'未找到区域: {region}'}
        # 使用区县过滤
        qs = CellMeasurements.objects.filter(pt_month=month, qufen_id=county_id)
    else:
        qs = CellMeasurements.objects.filter(pt_month=month, city_id=city_id)

    if operator:
        mnc_map = {'移动': 0, '联通': 1, '电信': 11}
        mnc = mnc_map.get(operator)
        if mnc is not None:
            qs = qs.filter(mnc=mnc)
    if network:
        cell_type = '4' if network == '4G' else '5' if network == '5G' else None
        if cell_type:
            qs = qs.filter(cell_type=cell_type)
    if band:
        qs = qs.filter(band_name=band)

    if stat_type == 'cell_count':
        count = qs.count()
        return {'count': count}
    elif stat_type == 'sample_sum':
        total = qs.aggregate(Sum('num_all'))['num_all__sum'] or 0
        return {'total_samples': total}
    else:
        return {'error': f'不支持的统计类型: {stat_type}'}

def build_report_url_from_params(params, context):
    """根据参数和上下文构建报表跳转 URL"""
    region = params.get('region') or context.get('regionName')
    network = params.get('network') or context.get('network') or '4G'
    month = params.get('month') or context.get('month') or get_current_month()

    if not region:
        # 如果上下文中没有区域，尝试从 code 获取区域名称（可选）
        code = context.get('code')
        if code and context.get('level') == 'city':
            city = CityRegionMapping.objects.filter(city_code=code).first()
            if city:
                region = city.city_name
        if not region:
            return None

    # 复用地图跳转的区域识别逻辑
    city_id = get_code_by_region_name(region, 'city')
    if city_id:
        level = 'city'
        code = city_id
    else:
        county_id = get_code_by_region_name(region, 'county')
        if county_id:
            level = 'county'
            code = county_id
        else:
            # 如果找不到，尝试区县级（兼容老逻辑）
            code = get_code_by_region_name(region, 'county')
            if code:
                level = 'county'
            else:
                return None

    return f'/gis/report/{level}/{code}/?month={month}&network={network}'

    # 获取区域代码
    code = get_code_by_region_name(region, level)
    if not code:
        # 如果找不到，尝试区县级
        code = get_code_by_region_name(region, 'county')
        if code:
            level = 'county'
    if not code:
        return None
    return f'/gis/report/{level}/{code}/?month={month}&network={network}'

def apply_filter_from_params(params, context):
    """生成地图筛选参数，合并上下文中的区域信息"""
    filter_params = {
        'operators': [params.get('operator')] if params.get('operator') else [],
        'networks': [params.get('network')] if params.get('network') else [],
        'bands': [params.get('band')] if params.get('band') else [],
        'month': context.get('month', get_current_month()),
    }
    # 处理区域
    region = params.get('region') or context.get('regionName')
    if region:
        # 判断是城市还是区县（简单规则：若包含“市”或“区”等，可更精确）
        if '市' in region or '区' in region:
            filter_params['city'] = region
        else:
            filter_params['county'] = region
    return filter_params

# ==================== DeepSeek 轻量解析（带上下文） ====================

def deepseek_parse(user_text, context=None):
    if not DEEPSEEK_API_KEY:
        logger.error("DEEPSEEK_API_KEY 未配置")
        return None

    headers = {
        'Authorization': f'Bearer {DEEPSEEK_API_KEY}',
        'Content-Type': 'application/json'
    }

    context = context or {}
    context_str = ""
    if context:
        context_str = f"""
当前上下文信息：
- 页面类型：{context.get('page')}
- 区域层级：{context.get('level')}，区域名称：{context.get('regionName')}，代码：{context.get('code')}
- 当前网络制式：{context.get('network')}，当前月份：{context.get('month')}
- 当前报表标签页：{context.get('tab')}
如果用户没有明确指定区域、网络等，可以沿用上述上下文中的值。
注意：只有当页面类型为 "report" 时，才可能执行 "switch_tab" 动作。如果用户在非报表页面要求切换标签页，应返回错误或忽略。
"""

    system_prompt = """
你是一个智能助手，负责解析用户关于网络规划系统的查询。请提取以下信息并以 JSON 返回。

动作类型 (action) 可以是：
- "query_data"：统计查询（小区数、采样点等）
- "open_report"：打开报表页面
- "filter_map"：地图筛选（跳转城市/区县/全省）
- "navigate"：页面跳转（如“返回地图”）
- "switch_tab"：切换报表标签页（仅当当前页面为报表时有效）

参数 (params) 应包含：
- region: 区域名称（如“武汉”、“恩施市”），可选
- operator: 运营商（“移动”、“联通”、“电信”），可选
- network: 网络制式（“4G”或“5G”），可选
- band: 频段（如“800M”），可选
- stat_type: 统计类型（“cell_count”或“sample_sum”），默认“cell_count”
- target: 导航目标（“map”）
- tab: 报表标签页名称，可选值：
    - "scale"（规模）
    - "quality"（质量）
    - "frequency"（频段分布）
    - "share"（电联重耕共享）
    - "band_share"（电联800M/900M共享分析）

示例：
用户："武汉移动有多少5G小区"
输出：{"action": "query_data", "params": {"region": "武汉", "operator": "移动", "network": "5G", "stat_type": "cell_count"}}

用户："打开孝感4G报表"
输出：{"action": "open_report", "params": {"region": "孝感", "network": "4G"}}

用户："筛选恩施市移动4G基站"
输出：{"action": "filter_map", "params": {"region": "恩施市", "operator": "移动", "network": "4G"}}

用户："返回地图"
输出：{"action": "navigate", "params": {"target": "map"}}

用户："打开襄阳地图"
输出：{"action": "filter_map", "params": {"region": "襄阳"}}

用户："看规模"（仅在报表页面时）
输出：{"action": "switch_tab", "params": {"tab": "scale"}}

用户："看质量"
输出：{"action": "switch_tab", "params": {"tab": "quality"}}

用户："看频段分布"
输出：{"action": "switch_tab", "params": {"tab": "frequency"}}

用户："看电联重耕共享"
输出：{"action": "switch_tab", "params": {"tab": "share"}}

用户："看800M/900M共享分析"
输出：{"action": "switch_tab", "params": {"tab": "band_share"}}

请只输出 JSON，不要其他内容。
"""
    system_prompt += context_str

    payload = {
        'model': 'deepseek-chat',
        'messages': [
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': user_text}
        ],
        'temperature': 0.1,
        'max_tokens': 300
    }

    try:
        resp = requests.post(DEEPSEEK_ENDPOINT, headers=headers, json=payload, timeout=10)
        resp.raise_for_status()
        result = resp.json()
        content = result['choices'][0]['message']['content']
        import re
        match = re.search(r'```json\n(.*?)\n```', content, re.DOTALL)
        if match:
            json_str = match.group(1)
        else:
            json_str = content
        intent = json.loads(json_str)
        return intent
    except Exception as e:
        logger.exception("DeepSeek 解析失败")
        return None

# ==================== 腾讯云 ASR ====================

def tencent_asr(audio_bytes):
    """语音识别，返回文本"""
    with tempfile.NamedTemporaryFile(delete=False, suffix='.webm') as tmp_in:
        tmp_in.write(audio_bytes)
        tmp_in_path = tmp_in.name

    tmp_out_path = tmp_in_path + '.wav'
    cmd = ['ffmpeg', '-i', tmp_in_path, '-ar', '16000', '-ac', '1', '-f', 'wav', '-y', tmp_out_path]
    try:
        subprocess.run(cmd, check=True, capture_output=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"ffmpeg 转换失败: {e.stderr.decode()}")
        raise Exception("音频格式转换失败")
    finally:
        os.unlink(tmp_in_path)

    with open(tmp_out_path, 'rb') as f:
        wav_bytes = f.read()
    os.unlink(tmp_out_path)

    cred = credential.Credential(settings.TENCENT_SECRET_ID, settings.TENCENT_SECRET_KEY)
    httpProfile = HttpProfile()
    httpProfile.endpoint = "asr.tencentcloudapi.com"
    httpProfile.reqTimeout = 120
    clientProfile = ClientProfile()
    clientProfile.httpProfile = httpProfile
    client = asr_client.AsrClient(cred, settings.TENCENT_ASR_REGION, clientProfile)

    audio_base64 = base64.b64encode(wav_bytes).decode()
    req = models.SentenceRecognitionRequest()
    req.EngSerViceType = "16k_zh"
    req.SourceType = 1
    req.VoiceFormat = "wav"
    req.Data = audio_base64
    req.DataLen = len(wav_bytes)

    resp = client.SentenceRecognition(req)
    return resp.Result

# ==================== Agent 入口 ====================


@csrf_exempt
def agent_endpoint(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    text = request.POST.get('text')
    audio_file = request.FILES.get('audio')
    is_voice = False

    # 获取上下文
    context_json = request.POST.get('context')
    context = json.loads(context_json) if context_json else {}

    # 语音识别
    if audio_file:
        try:
            audio_bytes = audio_file.read()
            text = tencent_asr(audio_bytes)
            if not text:
                return JsonResponse({'action': 'error', 'message': '语音识别失败，请重试'})
            is_voice = True
        except Exception as e:
            logger.exception("ASR 识别异常")
            return JsonResponse({'action': 'error', 'message': f'语音识别异常：{str(e)}'})

    if not text:
        return JsonResponse({'action': 'error', 'message': '请输入内容'})

    # 意图解析（传入上下文）
    intent = deepseek_parse(text, context)

    if not intent:
        return JsonResponse({'action': 'error', 'message': '无法理解您的请求，请尝试示例："恩施市本月新增的5G基站"'})
    

    action = intent.get('action')
    params = intent.get('params', {})
    message = intent.get('message', '已处理')


    print("=== 收到的 context:", context)
    # 合并上下文到 params（用于 query_data）
    if context:
        if not params.get('region') and context.get('regionName'):
            params['region'] = context['regionName']
        if not params.get('operator') and context.get('operator'):
            params['operator'] = context['operator']
        if not params.get('network') and context.get('network'):
            params['network'] = context['network']


    # 强制根据用户文本中的关键词修正网络制式（在 params 定义之后）
    if '5G' in text and '4G' not in text:
        params['network'] = '5G'
        params['networks'] = ['5G']
    elif '4G' in text and '5G' not in text:
        params['network'] = '4G'
        params['networks'] = ['4G']

    print("=== 修正后的 params:", params)

    # 根据动作分发
    response_data = None

    if action == 'query_data':
        data = execute_safe_query(params)
        # 构建新上下文（本次查询的有效参数）
        new_context = {
            'regionName': params.get('region') or context.get('regionName'),
            'operator': params.get('operator') or context.get('operator'),
            'network': params.get('network') or context.get('network'),
            'stat_type': params.get('stat_type', 'cell_count')
        }

        
      
        response_data = {
            'action': 'query_result',
            'data': data,
            'message': message,
            'new_context': new_context,
            'debug': {'text': text, 'intent': intent}
        }

    elif action == 'open_report':
        region = params.get('region') or context.get('regionName')
        network = params.get('network') or context.get('network') or '4G'
        month = params.get('month') or context.get('month') or get_current_month()

        if region in ['全省', '湖北省', '湖北']:
            url = f'/gis/report/province/420000/?month={month}&network={network}'
            response_data = {
                'action': 'goto_report',
                'params': {'url': url},
                'message': '正在打开全省报表'
            }
        else:
            level, code, city_code, name = resolve_place(region)
            if level == 'city':
                url = f'/gis/report/city/{code}/?month={month}&network={network}'
                response_data = {
                    'action': 'goto_report',
                    'params': {'url': url},
                    'message': f'正在打开{name}{network}报表'
                }
            elif level == 'county':
                url = f'/gis/report/county/{code}/?month={month}&network={network}'
                response_data = {
                    'action': 'goto_report',
                    'params': {'url': url},
                    'message': f'正在打开{name}{network}报表'
                }
            else:
                response_data = {'action': 'error', 'message': f'未找到区域: {region}'}

    elif action == 'filter_map':
        region = params.get('region')
        if region:
            level, code, city_code, name = resolve_place(region)
            if level == 'province':
                response_data = {
                    'action': 'update_map',
                    'province': True,
                    'message': '正在打开全省地图'
                }
            elif level == 'city':
                response_data = {
                    'action': 'update_map',
                    'city_code': code,
                    'city_name': name,
                    'message': f'正在打开{name}地图'
                }
            elif level == 'county':
                response_data = {
                    'action': 'update_map',
                    'county_id': code,
                    'county_name': name,
                    'message': f'正在打开{name}地图'
                }
            else:
                response_data = {'action': 'error', 'message': f'未找到区域: {region}'}
        else:
            response_data = {'action': 'error', 'message': '未提供区域名称'}







    elif action == 'switch_tab':
        tab = params.get('tab')
        if tab in ['scale', 'quality', 'frequency', 'share', 'ranking', 'band_share']:
            response_data = {
                'action': 'switch_tab',
                'tab': tab,
                'message': f'已切换到{tab}标签页'
            }
        else:
            response_data = {'action': 'error', 'message': f'未知标签页: {tab}'}

    elif action == 'navigate':
        target = params.get('target')
        if target == 'map':
            response_data = {
                'action': 'redirect',
                'url': '/gis/map/',
                'message': '正在返回地图'
            }
        else:
            response_data = {'action': 'error', 'message': f'未知导航目标: {target}'}
    else:
        response_data = {'action': 'error', 'message': f'不支持的操作: {action}'}

    # 如果是语音输入，附加用户文本
    if is_voice:
        response_data['user_text'] = text

    return JsonResponse(response_data)

def get_city_id_by_name(city_name):
    try:
        mapping = CityRegionMapping.objects.filter(city_name__icontains=city_name).first()
        return mapping.city_code if mapping else None
    except Exception as e:
        logger.exception(f"查询城市ID失败: {e}")
        return None

def get_qufen_id_by_name(county_name):
    try:
        qufen = GisQufen.objects.filter(county__icontains=county_name).first()
        return qufen.id if qufen else None
    except Exception as e:
        logger.exception(f"查询区县ID失败: {e}")
        return None

def execute_safe_query(params):
    print("=== execute_safe_query 收到的 params:", params)
    # 兼容单数 operator 和 network
    if 'operator' in params and not params.get('operators'):
        params['operators'] = [params['operator']]
    if 'network' in params and not params.get('networks'):
        params['networks'] = [params['network']]

    region = params.get('region')
    month = params.get('month')
    if month is None:
        month = '202602'
    operators = params.get('operators', [])
    networks = params.get('networks', [])
    bands = params.get('bands', [])
    query_type = params.get('query_type', 'count')

    if not region:
        return [] if query_type == 'list' else {'count': 0}

    # 获取区域代码
    city_id = get_city_id_by_name(region)
    if city_id:
        filters = [f"pt_month = {month}", f"city_id = {city_id}"]
    else:
        qufen_id = get_qufen_id_by_name(region)
        if qufen_id:
            filters = [f"pt_month = {month}", f"qufen_id = '{qufen_id}'"]
        else:
            return [] if query_type == 'list' else {'count': 0}

    # 添加运营商、网络、频段筛选
    if operators:
        mnc_map = {'移动': 0, '联通': 1, '电信': 11}
        mnc_list = [str(mnc_map[op]) for op in operators if op in mnc_map]
        if mnc_list:
            filters.append(f"mnc IN ({','.join(mnc_list)})")
    if networks:
        net_map = {'4G': '4', '5G': '5'}
        net_list = [f"'{net_map[net]}'" for net in networks if net in net_map]
        if net_list:
            filters.append(f"cell_type IN ({','.join(net_list)})")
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

# def get_code_by_region_name(region_name, level='city'):
#     print(f"get_code_by_region_name 调用: region_name={region_name}, level={level}")
#     if level == 'province':
#         print("=== 调用栈 ===")
#         traceback.print_stack()
#     if not region_name:
#         return None
#     region_name = region_name.strip()
#     if level not in ['city', 'county']:
#         print(f"无效的 level: {level}，请使用 'city' 或 'county'")
#         return None
#     # 调试用，如需查看调用栈可取消注释
#     # traceback.print_stack()
#     if level == 'city':
#         from .models import CityRegionMapping
#         city = CityRegionMapping.objects.filter(city_name__icontains=region_name).first()
#         print(f"查询城市结果: {city.city_name if city else None}")
#         if city:
#             return city.city_code
#         # 去除“市”、“州”等后缀再试
#         name_clean = region_name.replace('市', '').replace('州', '')
#         if name_clean != region_name:
#             city = CityRegionMapping.objects.filter(city_name__icontains=name_clean).first()
#             if city:
#                 return city.city_code
#         return None
#     elif level == 'county':
#         from .models import GisQufen
#         county = GisQufen.objects.filter(county__icontains=region_name).first()
#         return county.id if county else None
#     return None

# from django.http import JsonResponse
# from .models import GisQufen, CityRegionMapping

