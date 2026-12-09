#!/usr/bin/env bash
# 回归测试：tests/ai 必须全部 FAIL（检出），tests/human 必须全部 PASS（不误报）。
# tests/accepted（可选，本地、不入库）放作者认可已发布的稿子：只报告 ✗ 数，不判失败，用来观察规则改动后的误报变化。
# 支持 .md / .html / .pptx；.pptx 需要 python-pptx，未安装时跳过。
cd "$(dirname "$0")/.."
miss=0; fp=0; na=0; nh=0
haspptx=$(python3 -c 'import pptx' 2>/dev/null && echo 1 || echo 0)
run() { python3 scripts/renhua_check.py "$1" >/dev/null; }
for f in tests/ai/*.{md,html,pptx}; do
  [ -e "$f" ] || continue; [[ $f == *.pptx && $haspptx == 0 ]] && continue
  na=$((na+1)); run "$f" && { echo "漏检 $f"; miss=$((miss+1)); }
done
for f in tests/human/*.{md,html,pptx}; do
  [ -e "$f" ] || continue; [[ $f == *.pptx && $haspptx == 0 ]] && continue
  nh=$((nh+1)); run "$f" || { echo "误报 $f"; fp=$((fp+1)); }
done
for f in tests/accepted/*.{md,html,pptx}; do
  [ -e "$f" ] || continue; [[ $f == *.pptx && $haspptx == 0 ]] && continue
  echo "已发布 $(basename "$f")：$(python3 scripts/renhua_check.py "$f" | sed -n 2p)"
done
[ $haspptx == 0 ] && echo "（未安装 python-pptx，跳过 .pptx 样本）"
echo "检出 $((na-miss))/$na，误报 $fp/$nh"
[ $miss -eq 0 ] && [ $fp -eq 0 ]
