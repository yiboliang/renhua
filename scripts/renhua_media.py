"""renhua_media.py - 把公众号 HTML 和 PPTX 转成 renhua_check.py 能读的文本，并做版面层检查。

load(path) 返回 (text, fails, warns, kind)：
  text  : Markdown 风格文本，第一行是 `# 标题`，加粗写成 **…**，小标题写成 `## …`，
          卡片、表格、列表里的短文本加 `- ` 前缀，避免被当成碎段落。
  fails : ✗ 版面问题（必须改）
  warns : ⚠ 版面问题（人工判断；模板规定的元素可放行）
  kind  : 'md' / 'html' / 'pptx'

HTML 部分只用标准库；PPTX 部分需要 python-pptx（pip install python-pptx）。
License: MIT
"""
import re, statistics
from html.parser import HTMLParser

EMOJI = re.compile('[\U0001F300-\U0001FAFF☀-➿⭐⬆↔-↪]')
BLOCK = {'p', 'section', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'blockquote',
         'table', 'tr', 'td', 'th', 'ul', 'ol', 'br', 'hr', 'figure', 'figcaption', 'header', 'footer'}
HEAD = {'h1': 1, 'h2': 2, 'h3': 3, 'h4': 4}
CARD_CSS = re.compile(r'(background(-color)?\s*:\s*(?!transparent|#fff\b|#ffffff\b|white\b|none\b)[^;]+|border(-left)?\s*:\s*\d|box-shadow)', re.I)


def _role(tag, style):
    """公众号排版常用 <p> 冒充小标题、列表和图注，按样式认回来。"""
    if tag != 'p': return None
    m = re.search(r'font-size\s*:\s*(\d+)', style); size = int(m.group(1)) if m else 15
    if re.search(r'font-weight\s*:\s*(bold|[6-9]00)', style) and size >= 17: return 'h3'
    if re.search(r'text-indent\s*:\s*-', style): return 'li'
    if size <= 13 or re.search(r'text-align\s*:\s*center', style): return 'aside'
    return None


def _width(s):
    return sum(0.5 if ord(c) < 128 else 1 for c in s)


class _HTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.buf = [], []
        self.stack = []            # (tag, is_card, role)
        self.title_tag, self.in_title, self.in_style = '', False, False
        self.heads, self.strongs, self.cur_strong = [], [], None
        self.blocks = []           # (kind, text, in_card)
        self.sections = [[]]       # 每个小标题下的块类型序列
        self.n_hr = self.n_gradient = self.n_flex = self.n_divbg = 0
        self.max_card_depth = 0

    def card_depth(self):
        return sum(1 for _, c, _r in self.stack if c)

    def flush(self, kind='p'):
        t = re.sub(r'\s+', ' ', ''.join(self.buf)).strip()
        self.buf = []
        if not t or t == '****':
            return
        in_card = self.card_depth() > 0
        in_table = any(tag in ('table', 'td', 'th') for tag, _c, _r in self.stack)
        self.blocks.append((kind, t, in_card))
        if kind.startswith('h'):
            lvl = HEAD.get(kind, 2)
            self.out.append('#' * max(2, lvl) + ' ' + t)
            self.heads.append(t)
            self.sections.append([])
        elif in_table or kind in ('li', 'aside') or (in_card and len(t) < 80):
            self.out.append('- ' + t)
            self.sections[-1].append('card' if in_card else kind)
        else:
            self.out.append(t)
            self.sections[-1].append('card' if in_card else 'p')

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        style = (d.get('style') or '').lower()
        if 'gradient' in style: self.n_gradient += 1
        if re.search(r'display\s*:\s*(flex|grid)', style): self.n_flex += 1
        if tag == 'title': self.in_title = True; return
        if tag == 'style': self.in_style = True; return
        if tag == 'hr': self.n_hr += 1
        if tag in BLOCK:
            self.flush(self._kind())
        if tag in ('strong', 'b'):
            self.buf.append('**'); self.cur_strong = []
            return
        if tag in ('br',):
            return
        is_card = bool(CARD_CSS.search(style)) and tag in ('section', 'div', 'table', 'p', 'blockquote')
        if tag == 'div' and re.search(r'background', style): self.n_divbg += 1
        self.stack.append((tag, is_card, _role(tag, style)))
        self.max_card_depth = max(self.max_card_depth, self.card_depth())

    def _kind(self):
        for tag, _c, role in reversed(self.stack):
            if tag in HEAD or tag == 'li': return tag
            if role: return role
        return 'p'

    def handle_endtag(self, tag):
        if tag == 'title': self.in_title = False; return
        if tag == 'style': self.in_style = False; return
        if tag in ('strong', 'b'):
            self.buf.append('**')
            if self.cur_strong is not None:
                self.strongs.append(''.join(self.cur_strong).strip()); self.cur_strong = None
            return
        if tag in BLOCK:
            self.flush(self._kind())
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]; break

    def handle_data(self, data):
        if self.in_style: return
        if self.in_title: self.title_tag += data; return
        self.buf.append(data)
        if self.cur_strong is not None: self.cur_strong.append(data)


def load_html(path):
    src = open(path, encoding='utf-8').read()
    src = re.sub(r'<script.*?</script>', '', src, flags=re.S | re.I)
    p = _HTML(); p.feed(src); p.flush()
    fails, warns = [], []
    title = p.title_tag.strip()
    lines = p.out
    if not title:
        h1 = next((l for l in lines if l.startswith('## ')), '')
        title = h1[3:]
    text = '# ' + title + '\n' + '\n'.join(lines) if title else '\n'.join(lines)

    # 微信兼容（顺带查）
    if p.n_gradient: fails.append(f'[排版·渐变] {p.n_gradient} 处（微信粘贴会丢，也是 AI 版面常见装饰）')
    if p.n_flex: fails.append(f'[排版·flex/grid] {p.n_flex} 处（微信不支持）')
    if p.n_divbg: warns.append(f'[排版·div 色块] {p.n_divbg} 处（微信易吃掉，改用 section）')
    # P1 加粗
    tagged = [m.group(1) for k, t, c in p.blocks if k == 'p' and not c
              for m in [re.match(r'^\*\*([^*]{1,10}[：:])\*\*', t)] if m]
    if tagged: fails.append('[排版·标签式加粗] ' + '、'.join(tagged[:5]))
    paras = [t for k, t, c in p.blocks if k == 'p' and not c and len(t) > 30]
    if len(paras) >= 6:
        with_bold = sum(1 for t in paras if '**' in t)
        if with_bold / len(paras) > 0.6:
            warns.append(f'[排版·加粗过密] {with_bold}/{len(paras)} 段有加粗，只留真正要读者停下的句子')
    # P2 每节同一套路
    sigs = [tuple(dict.fromkeys(s)) for s in p.sections[1:] if s]
    if len(sigs) >= 3:
        common = max(set(sigs), key=sigs.count)
        if sigs.count(common) >= 3 and 'card' in common and len(common) >= 2:
            warns.append(f'[排版·每节同构] {sigs.count(common)} 节都是「' + '→'.join(common) + '」')
    ends_card = [s[-1] == 'card' for s in p.sections[1:] if s]
    if len(ends_card) >= 3 and all(ends_card):
        warns.append('[排版·每节金句卡收尾] 每个小节都以卡片收尾')
    # P3 小标题
    hs = [h for h in p.heads if h != title]
    if any(EMOJI.search(h) for h in hs):
        fails.append('[排版·emoji 小标题] ' + '、'.join(h for h in hs if EMOJI.search(h))[:60])
    if len(hs) >= 3:
        lens = [_width(re.sub(r'^\d+\s*', '', h)) for h in hs]
        same = max(set(lens), key=lens.count)
        if lens.count(same) >= 3 and lens.count(same) / len(lens) >= 0.75:
            warns.append(f'[排版·对仗标题] {lens.count(same)} 个小标题都是 {same:g} 字：' + ' / '.join(hs[:4]))
    # P4 装饰
    if p.max_card_depth >= 2: warns.append(f'[排版·卡片套卡片] 最深 {p.max_card_depth} 层')
    if p.n_hr > 3: warns.append(f'[排版·分隔线] {p.n_hr} 条')
    # P5 列表滥用
    lis = sum(1 for k, _, _ in p.blocks if k == 'li')
    if lis and len(paras) and lis / (lis + len(paras)) > 0.4:
        warns.append(f'[排版·列表滥用] 列表项 {lis} 条，正文段 {len(paras)} 段')
    return text, fails, warns, 'html'


def load_pptx(path):
    try:
        from pptx import Presentation
        from pptx.util import Emu
    except ImportError:
        raise SystemExit('读取 .pptx 需要 python-pptx：pip install python-pptx')
    prs = Presentation(path)
    W = prs.slide_width or Emu(12192000)
    fails, warns, out = [], [], []
    titles, layouts, bullets, sizes = [], [], [], []
    for i, s in enumerate(prs.slides, 1):
        tshape = s.shapes.title
        title = tshape.text_frame.text.strip() if tshape is not None and tshape.has_text_frame else ''
        items, chars = [], 0
        for sh in s.shapes:
            if tshape is not None and sh.shape_id == tshape.shape_id: continue
            if sh.has_text_frame:
                for para in sh.text_frame.paragraphs:
                    t = ''.join(r.text for r in para.runs).strip()
                    if not t: continue
                    b = any(r.font.bold for r in para.runs)
                    items.append(('**' + t + '**') if b and len(para.runs) == 1 else t)
                    chars += len(t)
            if getattr(sh, 'has_table', False):
                for row in sh.table.rows:
                    cells = ' | '.join(c.text.strip() for c in row.cells)
                    if cells.strip(' |'): items.append(cells); chars += len(cells)
            # 装饰色条：很扁、很长的自选图形，且没有文字
            try:
                if sh.shape_type is not None and int(sh.shape_type) in (1,) and not (sh.has_text_frame and sh.text_frame.text.strip()):
                    if sh.height and sh.width and sh.height < W * 0.012 and sh.width > W * 0.08:
                        warns.append(f'[PPT·装饰色条] 第 {i} 页（模板自带的放行）')
            except Exception:
                pass
            if int(getattr(sh, 'shape_type', 0) or 0) == 9:
                warns.append(f'[PPT·装饰线] 第 {i} 页')
        titles.append(title); layouts.append(s.slide_layout.name); bullets.append(len(items)); sizes.append(chars)
        out.append(f'## {title or f"第{i}页"}')
        out.extend('- ' + t for t in items)
        if title.endswith(('。', '.')): fails.append(f'[PPT·标题句号] 第 {i} 页「{title[:20]}」')
        if re.search(r'^(关于.{0,20}的(分析|介绍|汇报|思考)|.{0,10}(概述|简介|背景介绍|总结)$)', title):
            warns.append(f'[PPT·标题不是结论] 第 {i} 页「{title[:20]}」')
        if EMOJI.search(title + ''.join(items)): warns.append(f'[PPT·emoji] 第 {i} 页')
    n = len(titles)
    deck = titles[0] if titles and titles[0] else ''
    if n:
        last = (titles[-1] + ' '.join(out[-3:])).lower()
        if re.search(r'谢谢|感谢聆听|thank|q\s*&\s*a|questions', last):
            warns.append('[PPT·谢谢页] 最后一页是「谢谢 / Q&A」，换成结论或下一步')
    run = 1
    for i in range(1, n):
        run = run + 1 if layouts[i] == layouts[i - 1] and bullets[i] > 0 else 1
        if run == 3: warns.append(f'[PPT·版式重复] 第 {i-1}–{i+1} 页同一版式「{layouts[i]}」')
    run = 1
    for i in range(1, n):
        run = run + 1 if bullets[i] == bullets[i - 1] == 3 else 1
        if run == 3: warns.append(f'[PPT·凑三] 第 {i-1}–{i+1} 页都是 3 个要点')
    body_sizes = [c for c in sizes if c > 0]
    if len(body_sizes) >= 5:
        cv = statistics.pstdev(body_sizes) / max(1, statistics.mean(body_sizes))
        if cv < 0.2: warns.append(f'[PPT·密度一样] 各页字数变异系数 {cv:.2f}')
    text = ('# ' + deck + '\n' if deck else '') + '\n'.join(out)
    return text, fails, warns, 'pptx'


def load(path):
    low = path.lower()
    if low.endswith(('.html', '.htm')): return load_html(path)
    if low.endswith('.pptx'): return load_pptx(path)
    return open(path, encoding='utf-8').read(), [], [], 'md'
