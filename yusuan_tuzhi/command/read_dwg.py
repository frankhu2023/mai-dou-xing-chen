#!/usr/bin/env python
import subprocess
import tempfile
import os
import ezdxf

def dwg_to_dxf(dwg_path):
    """将 DWG 转换为临时 DXF 文件，返回 DXF 路径"""
    if not os.path.exists(dwg_path):
        raise FileNotFoundError(f"DWG文件不存在: {dwg_path}")
    fd, dxf_path = tempfile.mkstemp(suffix='.dxf')
    os.close(fd)
    cmd = ['dwg2dxf', '-v', '2000', '-o', dxf_path, dwg_path]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"转换失败: {result.stderr}")
    return dxf_path

def read_dxf_entities(dxf_path):
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    blocks = {}
    for entity in msp.query('INSERT'):
        block_name = entity.dxf.name
        blocks[block_name] = blocks.get(block_name, 0) + 1
    texts = []
    for entity in msp.query('TEXT'):
        texts.append(entity.dxf.text)
    lines = list(msp.query('LINE'))
    return blocks, texts, lines

if __name__ == '__main__':
    # 请修改为您的 DWG 文件实际路径（WSL 路径）
    dwg_file = r'/mnt/c/Users/13707/Desktop/编程资料/预算图纸/方案0402/方案0402/方案/65.荆门掇刀鹰美工厂-H5S.dwg'
    try:
        dxf_file = dwg_to_dxf(dwg_file)
        print(f"转换成功，临时文件: {dxf_file}")
        blocks, texts, lines = read_dxf_entities(dxf_file)
        print("图块统计:", blocks)
        print("文本内容（前50条）:", texts[:50])
        print("线段数量:", len(lines))
        # 清理临时文件
        os.unlink(dxf_file)
    except Exception as e:
        print("错误:", e)