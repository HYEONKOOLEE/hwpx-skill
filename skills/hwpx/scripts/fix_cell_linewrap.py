#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_cell_linewrap.py — 표 셀의 '한 줄로 입력(글자 압축)' 속성을 '줄 바꿈'으로 바꾼다(R12)

왜 필요한가
-----------
양식의 셀 중에는 [표/셀 속성 > 셀 > 한 줄로 입력]이 켜진 칸이 있다.
XML로는 <hp:subList lineWrap="SQUEEZE">다. 양식 예시 문장이 짧으면 티가 나지 않지만,
긴 내용을 채우면 한글이 줄을 바꾸지 않고 **글자를 가로로 눌러 한 줄에 겹쳐 찍는다.**
레이아웃 캐시(linesegarray) 문제와 증상이 비슷하지만 원인이 달라서 clear_layout_cache.py로는
고쳐지지 않고, .hwp·.hwpx 모두에서 똑같이 나타난다.

판정
----
lineWrap="SQUEEZE"인 셀 가운데
셀 안 단락 하나라도 셀 안쪽 폭에 한 줄로 들어가지 않는(추정) 셀만 BREAK로 바꾼다.
짧은 라벨 칸(이름·직위, '경력/기술서'처럼 짧은 줄 여러 개)은 양식 의도대로 둔다.
추정은 한글 1.0em·영문/숫자 0.55em 기준이라 경계선 근처는 --dry 결과를 눈으로 확인한다.

사용법
------
python3 fix_cell_linewrap.py in.hwpx [out.hwpx] [--dry] [--check]
  --dry    바꾸지 않고 대상 셀만 출력
  --check  대상 셀이 하나라도 있으면 종료코드 2 (검증 단계용)
실행 후 clear_layout_cache.py → verify_hwpx.py 를 돌린다.
"""
import sys, re, os, zipfile
from lxml import etree

P = '{http://www.hancom.co.kr/hwpml/2011/paragraph}'
H = '{http://www.hancom.co.kr/hwpml/2011/head}'


def own(p):
    return ''.join((t.text or '') for r in p.findall(P + 'run') for t in r.findall(P + 't'))


def em(s):
    return sum(0.55 if ord(c) < 0x2E80 else 1.0 for c in s)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        print(__doc__); sys.exit(1)
    src = args[0]; out = args[1] if len(args) > 1 else src
    dry, check = '--dry' in sys.argv, '--check' in sys.argv
    z = zipfile.ZipFile(src)
    hdr = etree.fromstring(z.read('Contents/header.xml'))
    ch = {e.get('id'): int(e.get('height', '1000')) for e in hdr.iter(H + 'charPr')}
    secs = {n: etree.fromstring(z.read(n)) for n in z.namelist() if re.match(r'Contents/section\d+\.xml$', n)}
    hits = []
    for name, root in secs.items():
        for tc in root.iter(P + 'tc'):
            sub = tc.find(P + 'subList')
            if sub is None or sub.get('lineWrap') != 'SQUEEZE':
                continue
            w = int(tc.find(P + 'cellSz').get('width'))
            cm = tc.find(P + 'cellMargin')
            l = int(cm.get('left', '510')) if cm is not None else 510
            r = int(cm.get('right', '510')) if cm is not None else 510
            inner = max(w - l - r, 500)
            paras = [p for p in sub.findall(P + 'p')]
            over = False
            for p in paras:
                size = max([ch.get(ru.get('charPrIDRef'), 1000) for ru in p.findall(P + 'run')] or [1000])
                if em(own(p)) * size > inner:
                    over = True
            texts = [own(p) for p in paras if own(p).strip()]
            if over:
                a = tc.find(P + 'cellAddr')
                hits.append((name, a.get('rowAddr'), a.get('colAddr'), (texts[0] if texts else '')[:24]))
                if not dry and not check:
                    sub.set('lineWrap', 'BREAK')
    for h in hits:
        print(f'[linewrap] {h[0]} r{h[1]}c{h[2]} SQUEEZE→BREAK  "{h[3]}"')
    if check:
        print(f'[linewrap] 글자 압축 셀 {len(hits)}개' + (' — fix_cell_linewrap.py 실행 필요' if hits else ' (정상)'))
        sys.exit(2 if hits else 0)
    if dry or not hits:
        print(f'[linewrap] 대상 {len(hits)}개' + (' (dry)' if dry else ''))
        return
    data = {n: b'<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>' + etree.tostring(r_, encoding='utf-8')
            for n, r_ in secs.items()}
    tmp = out + '.tmp'
    with zipfile.ZipFile(tmp, 'w') as zo:
        for it in sorted(z.infolist(), key=lambda i: i.filename != 'mimetype'):
            d = data.get(it.filename) or z.read(it.filename)
            zi = zipfile.ZipInfo(it.filename, date_time=it.date_time)
            zi.compress_type = zipfile.ZIP_STORED if it.filename == 'mimetype' else zipfile.ZIP_DEFLATED
            zi.external_attr = it.external_attr
            zo.writestr(zi, d)
    os.replace(tmp, out)
    print(f'[linewrap] {len(hits)}개 셀 수정 → {out}')


if __name__ == '__main__':
    main()
