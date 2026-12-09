"""生成 HTML / PPTX 回归样本：python3 tests/fixtures/make_fixtures.py（PPTX 需要 python-pptx）。"""
import os, re, html
from pathlib import Path
T = Path(__file__).resolve().parent.parent

# 人写 HTML：把 tests/human/h01.md 原样包成公众号排版，版面干净
md = (T / 'human/h01.md').read_text(encoding='utf-8').splitlines()
body = []
for l in md[1:]:
    if not l.strip(): continue
    l = html.escape(l)
    l = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', l)
    body.append(f'<p style="font-size:15px;line-height:1.85;color:#1D1D1F">{l}</p>')
(T / 'human/w01.html').write_text(
    '<!DOCTYPE html><html><head><meta charset="utf-8"><title>' + html.escape(md[0][2:]) + '</title></head><body><section>'
    + ''.join(body) + '</section></body></html>', encoding='utf-8')

# AI 腔 HTML：文字本身干净一些，主要靠版面露馅
card = '<section style="background-color:#F5F5F7;border:1px solid #ccc;padding:12px"><section style="background:#fff;box-shadow:0 1px 3px #999"><p><strong>{}</strong></p></section></section>'
secs = [('🚀 需求侧：订单排满', '订单已经排到明年三季度，交期从八周拉长到十四周。', '需求是硬的'),
        ('💡 供给侧：良率爬坡', '激光器良率还在六成左右徘徊，两家供应商都没给出时间表。', '供给是软的'),
        ('🔥 价格侧：报价坚挺', '主流报价稳定在五百美元上下，季度降幅不到百分之三。', '价格是稳的')]
parts = []
for h, p, c in secs:
    parts.append(f'<h2>{h}</h2><p><strong>结论：</strong>{p}</p>' + card.format(c))
(T / 'ai/w01.html').write_text(
    '<!DOCTYPE html><html><head><meta charset="utf-8"><title>光模块的三重变化</title></head>'
    '<body><section style="background:linear-gradient(90deg,#6a5cff,#3ec6ff);display:flex"><p>光模块观察</p></section>'
    + ''.join(parts) + '</body></html>', encoding='utf-8')

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.enum.shapes import MSO_SHAPE
except ImportError:
    print('未安装 python-pptx，跳过 PPTX 样本'); raise SystemExit

def deck(path, slides, bars=False):
    prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    s = prs.slides.add_slide(prs.slide_layouts[0])
    s.shapes.title.text = slides[0][0]; s.placeholders[1].text = slides[0][1][0]
    for t, items in slides[1:]:
        s = prs.slides.add_slide(prs.slide_layouts[1])
        s.shapes.title.text = t
        tf = s.placeholders[1].text_frame; tf.text = items[0]
        for it in items[1:]: tf.add_paragraph().text = it
        if bars:
            bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(1.4), Inches(6), Inches(0.06))
    prs.save(path)

deck(T / 'ai/p01.pptx', [
    ('光互联市场分析', ['2026 年度汇报']),
    ('关于市场的分析。', ['需求持续旺盛', '供给逐步改善', '价格保持稳定']),
    ('关于技术的分析', ['速率持续升级', '功耗不断下降', '成本稳步优化']),
    ('关于竞争的分析', ['头部格局稳固', '新进入者增多', '合作空间广阔']),
    ('谢谢', ['Q&A']),
], bars=True)
deck(T / 'human/p01.pptx', [
    ('800G 报价比我们预期晚降半年', ['2026-11 内部复盘']),
    ('卡点在 CW 光源良率，不在 EML 产能', ['EML 扩产按计划在 Q2 落地', 'CW 光源两家供应商良率比公开口径慢一个季度，Q3 财报会上才承认']),
    ('报价还在 500 美元上下，季度降幅不到 3%', ['对比去年我们内部假设的 400 美元', '差额主要来自激光器缺口，模块厂拿不到足够的料', '光引擎外采比例高的厂商受影响最大，自研光芯片的两家几乎没受影响']),
    ('下一步：Q1 前锁定第二家 CW 供应商', ['采购负责谈价，研发负责 Q1 前完成认证样品']),
])
print('ok')
