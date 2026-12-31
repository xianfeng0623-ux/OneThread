"""Offline, synthetic Chinese recall comparisons against the actual UI fallback."""
import json
from pathlib import Path
import statistics
import time

from playwright.sync_api import sync_playwright
import memory_bridge

SAMPLES = [
    ('家里的电脑配备了十二 GB 显存的显卡', '我的 GPU 容量够不够跑本地大模型'),
    ('日常往返公司都坐地铁', '我上班常用哪种交通工具'),
    ('本季度软件预算不超过三百元', '购买工具最多能花多少钱'),
    ('周末常去郊外拍摄野生鸟类', '休息日有什么户外爱好'),
    ('写程序时首选 Python', '我常用哪一种开发语言'),
    ('家中没有打印机，需要到附近文印店', '纸质文件在哪里打印'),
    ('我通常晚上十点半就睡觉', '我的作息是什么样的'),
    ('阅读长报告时喜欢先看到结论，再读证据', '调查文档应该按什么顺序写'),
    ('家里养了两只猫', '我有几只宠物'),
    ('公司电脑禁止安装第三方软件', '办公设备允许装哪些应用'),
    ('我最近在学西班牙语', '正在学习哪门外语'),
    ('我对花生过敏', '有哪些食物需要避免'),
]
UNRELATED = ['报税截止日是哪天', '我有哪种视频会员', '上次体检的血压值', '我在哪个城市出生', '钢琴比赛是几点']

def compare():
    rows=[r for r,q in SAMPLES]
    queries=[q for r,q in SAMPLES]+UNRELATED
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
        page=browser.new_page(offline=True)
        page.add_script_tag(content=(memory_bridge.ROOT/'memory_ui.js').read_text(encoding='utf8').split('function memoryFootprint')[0])
        baseline=page.evaluate('([rows,qs])=>qs.map(q=>localRecall(rows.map(text=>({text})),q))',[rows,queries])
        browser.close()
    semantic=[]
    timings=[]
    for q in queries:
        t=time.perf_counter()
        hits=memory_bridge.recall(q,rows)
        if hits is None:
            raise RuntimeError('Mem0 unavailable')
        timings.append(round(1000*(time.perf_counter()-t),1))
        semantic.append(hits)
    def counts(data):
        positives=data[:len(rows)]
        return dict(first=sum(bool(v) and v[0][0]==idx for idx,v in enumerate(positives)),
                    first5=sum(idx in [hit[0] for hit in v] for idx,v in enumerate(positives)),
                    false_positive=sum(bool(v) for v in data[len(rows):]))
    return dict(positive=len(rows),negative=len(UNRELATED),literal=counts(baseline),mem0=counts(semantic),
                cold_ms=timings[0],warm_median_ms=statistics.median(timings[1:]),
                env_mib=round(sum(f.stat().st_size for f in memory_bridge.PY.parents[1].rglob('*') if f.is_file())/1048576,1),
                results=semantic)

if __name__=='__main__':
    print(json.dumps(compare()))
