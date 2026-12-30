"""원본 사이트(ref.json)와 통합 웹앱의 계산 결과를 1:1 대조한다.

※ 탭 ②(해외 유배당)는 2026-12-30 부터 2026년 4Q FAINBRIDGE PDF 원문 기반으로 바뀌어
   구 시뮬레이터(ref.json 의 gfp)와 더 이상 대조하지 않는다 — 탭 ② 검증은 `test/verify_intl_2026q4.py` 가 맡는다.

사용:
  LD_LIBRARY_PATH=... PLAYWRIGHT_BROWSERS_PATH=... python3 test/compare_ref.py
"""
import json
import os
import re
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

PORT = 8766
LIVE = os.environ.get("VERIFY_URL", "").strip()
BASE = LIVE or f"http://127.0.0.1:{PORT}/index.html"
REF = "/workspace/work/extract/ref.json"

fails = []
checks = 0


def money(s):
    m = re.search(r"\$([\d,]+)", s or "")
    return int(m.group(1).replace(",", "")) if m else None


def pct(s):
    m = re.search(r"(-?[\d,]+\.?\d*)%", s or "")
    return float(m.group(1).replace(",", "")) if m else None


def cmp(name, got, want, tol=1):
    global checks
    checks += 1
    # 한쪽이 '값 없음(-)'이면 다른 쪽 0/None 도 같은 의미로 본다
    if got is None and (want is None or want == 0):
        return
    if want is None and (got is None or got == 0):
        return
    if got is None or want is None:
        fails.append(f"{name}: got={got} want={want}")
        return
    if abs(float(got) - float(want)) > tol:
        fails.append(f"{name}: got={got} want={want}")


def main():
    ref = json.load(open(REF, encoding="utf-8"))
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)],
                           cwd="/workspace/work/pension-comparison-app",
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    errs = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1500, "height": 1100}, locale="ko-KR")
            page = ctx.new_page()
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(BASE, wait_until="networkidle")
            page.wait_for_timeout(500)

            # ---- 탭 2 : 2026년 4Q FAINBRIDGE PDF 기준으로 교체됨 → test/verify_intl_2026q4.py 로 검증 ----

            # ---- 탭 3 : ITA ----
            for sc in ref["mm"]:
                tag = f"tab3 {sc['product']} term={sc['term']} monthly={sc['monthly']} rate={sc['rate']}"
                page.click('[data-tab="ita"]')
                page.wait_for_timeout(200)
                page.click('#itaProduct [data-product="%s"]' % sc["product"])
                page.wait_for_timeout(200)
                page.click('#itaTerms [data-term="%d"]' % sc["term"])
                page.fill("#itaUsd", str(sc["monthly"]))
                page.dispatch_event("#itaUsd", "input")
                page.fill("#itaRateInput", str(sc["rate"]))
                page.dispatch_event("#itaRateInput", "input")
                page.wait_for_timeout(300)
                rows = page.evaluate("""() => Array.from(document.querySelectorAll('#itaTable tbody tr')).map(tr => ({
                    year: tr.getAttribute('data-year'),
                    fv: (tr.querySelector('[data-k="fv"]') || {}).innerText || null,
                    ret: (tr.querySelector('[data-k="ret"]') || {}).innerText || null,
                    principal: (tr.querySelector('[data-k="principal"]') || {}).innerText || null,
                }))""")
                # ref rows: [term, principal+KRW, ret, fv, fvKRW]
                for refrow in sc["rows"]:
                    if "최소보증" in refrow[0]:
                        continue
                    year = refrow[0].replace("년 후", "").strip()
                    prow = next((r for r in rows if r["year"] == year), None)
                    if prow is None:
                        fails.append(f"{tag}: {year}년 행 없음")
                        continue
                    cmp(f"{tag} {year}y principal", money(prow["principal"]), money(refrow[1]))
                    cmp(f"{tag} {year}y ret", pct(prow["ret"]), pct(refrow[2]))
                    cmp(f"{tag} {year}y fv", money(prow["fv"]), money(refrow[3]))
                # 최소보증
                g = page.evaluate("""() => {
                    const tr = document.querySelector('#itaTable tr.guar-row');
                    if (!tr) return null;
                    return { fv: (tr.querySelector('[data-k="guar"]') || {}).innerText || null };
                }""")
                refg = [r for r in sc["rows"] if "최소보증" in r[0]]
                if refg:
                    if not g:
                        fails.append(f"{tag}: 최소보증 행 없음")
                    elif sc["product"] == "sp500":
                        cmp(f"{tag} guarantee", money(g["fv"]), money(refg[0][3]))

            print(f"errors: {errs[:3]}")
            b.close()
    finally:
        srv.terminate()

    print(f"\n=== {checks} comparisons, {len(fails)} mismatches ===")
    for f in fails[:40]:
        print(" MISMATCH:", f)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
