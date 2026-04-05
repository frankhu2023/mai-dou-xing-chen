import ezdxf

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
    dxf_file = '/home/erdong/projects/songguo_fenxi/first_test.dxf'
    try:
        blocks, texts, lines = read_dxf_entities(dxf_file)
        print("图块统计:", blocks)
        print("文本内容（前50条）:", texts[:50])
        print("线段数量:", len(lines))
    except Exception as e:
        print("错误:", e)