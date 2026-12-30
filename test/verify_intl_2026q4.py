"""탭 ② 해외 유배당 4종 (2026년 4Q FAINBRIDGE) 검증 — Playwright headless chromium

확인 항목
  · 2026년 4Q PDF 원문(가입설계서 기준 · 실납입액 선납 O · 선납 X)의 환급률과 화면 환급률 대조
    (test/fixtures/intl_2026q4_pdf_rates.json = PDF 표에 인쇄된 환급률, 722개 셀)
  · 2년납/5년납 × 기준 3종 × 인출 시나리오 6종 전환 시 숫자 갱신
  · 총 보험료 변경 시 해약환급금·인출액·실납입액이 총보험료 ÷ $100,000 으로 정확히 비례(0.5× / 2×)
  · 환급률·IRR 은 비례 환산에도 불변
  · 판매중 4종 + AXA 단종(하단 접기 · 회색 뱃지 · 비교표 담기 제외) 표시
  · 역산 모드 · 콘솔/페이지 에러 0 · 모바일(390x844) 가로 스크롤 없음

사용:
  LD_LIBRARY_PATH=/workspace/scratch/atk-libs/usr/lib/x86_64-linux-gnu \\
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright python3 test/verify_intl_2026q4.py
"""
import json
import math
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = "/workspace/work/pension-comparison-app"
PORT = 8793
BASE = f"http://127.0.0.1:{PORT}/index.html"
SHOT = os.path.join(ROOT, "screenshots")
DOCS = os.path.join(ROOT, "docs")
os.makedirs(SHOT, exist_ok=True)
os.makedirs(DOCS, exist_ok=True)

PDF_RATES = json.load(open(os.path.join(ROOT, "test", "fixtures", "intl_2026q4_pdf_rates.json"), encoding="utf-8"))
DATA = json.load(open(os.path.join(ROOT, "data", "source", "intl-2026q4-extract.json"), encoding="utf-8"))

PRODUCTS = ["generali", "sunlife", "chubb_mc", "chubb_blossom"]
PLANS = ["none", "5", "10", "15", "20", "25"]

passed = 0
failed = []


def check(name, cond, detail=""):
    global passed
    if cond:
        passed += 1
    else:
        failed.append((name, detail))
        print(f"FAIL: {name}  {str(detail)[:200]}")


def money(s):
    if s is None:
        return None
    s = s.replace("$", "").replace(",", "").strip()
    if s in ("", "-", "—"):
        return None
    return int(round(float(s)))


def pct(s):
    if s is None:
        return None
    s = s.replace("%", "").replace(",", "").strip()
    if s in ("", "-", "—"):
        return None
    return float(s)


def read_cards(page):
    return page.evaluate("""() => {
        const grab = (card) => {
            const get = (k) => { const el = card.querySelector('[data-k="' + k + '"]'); return el ? el.textContent.trim() : null; };
            const rows = [...card.querySelectorAll('.yield-table tbody tr')].map(tr => {
                const year = +tr.dataset.year;
                const cell = (k) => { const el = tr.querySelector('[data-k="' + k + '-' + year + '"]'); return el ? el.textContent.trim() : null; };
                const th = tr.querySelector('th');
                return { year, label: th ? th.textContent.trim() : '', g: cell('g'), sv: cell('sv'), acc: cell('acc'),
                         total: cell('total'), yield: cell('yield'), irr: cell('irr') };
            });
            return { company: card.dataset.company, totalActual: get('totalActual'), nominal: get('nominal'),
                     premium: get('premium'), annual: get('annual'), ratio: get('ratio'),
                     breakeven: get('breakeven'), breakevenG: get('breakevenG'),
                     annualWithdrawal: get('annualWithdrawal'), rows };
        };
        return [...document.querySelectorAll('#intlGrid .intl-card')].map(grab);
    }""")


def set_term(page, term):
    page.click(f'#intlTerm [data-term="{term}"]')
    page.wait_for_timeout(120)


def set_basis(page, basis):
    page.click(f'#intlBasis [data-basis="{basis}"]')
    page.wait_for_timeout(120)


def set_plan(page, plan):
    page.select_option("#intlWithdrawal", plan)
    page.wait_for_timeout(120)


def set_premium(page, value):
    page.fill("#intlPremium", value)
    page.dispatch_event("#intlPremium", "input")
    page.wait_for_timeout(120)


def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)], cwd=ROOT,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR")
            page = ctx.new_page()
            page.on("console", lambda m: errors.append("console:" + m.type + ": " + m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
            page.on("dialog", lambda d: d.accept())

            page.goto(BASE, wait_until="networkidle")
            page.wait_for_timeout(600)
            page.evaluate("localStorage.removeItem('ddp-intl-v1'); localStorage.removeItem('ddp-intl-v2');")
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(600)
            page.click('#tabbar .tab[data-tab="intl"]')
            page.wait_for_timeout(400)

            # ---------- 1. 기본 구조 ----------
            check("탭② 패널 표시", page.locator("#tab-intl").is_visible())
            cards = read_cards(page)
            check("판매중 4종 카드", [c["company"] for c in cards] == PRODUCTS, [c["company"] for c in cards])
            check("적용 기준 라벨", "2026년 4Q FAINBRIDGE 기준 (총 $100,000 대비 비례 환산)" in page.locator("#intlQuarterLabel").inner_text(),
                  page.locator("#intlQuarterLabel").inner_text())
            check("비례계수 라벨 ×1.00", "×1.00" in page.locator("#intlRatioLabel").inner_text(), page.locator("#intlRatioLabel").inner_text())
            check("기본 총보험료 $100,000", page.input_value("#intlPremium") == "100,000", page.input_value("#intlPremium"))
            st = page.evaluate("window.__intlTab.state()")
            check("기본 상태(2년납·선납 O·거치)", st["term"] == 2 and st["basis"] == "prepayO" and st["withdrawal"] == "none", st)

            # PDF 원문 실납입액 (2년납 선납 O)
            exp2o = {"generali": 96031, "sunlife": 96619, "chubb_mc": 93821, "chubb_blossom": 91321}
            for c in cards:
                check(f"2년납 선납O {c['company']} 총 실납입액 PDF값", money(c["totalActual"]) == exp2o[c["company"]],
                      (c["company"], c["totalActual"]))
            # 2년납 선납 O Sun Life 10년 해약환급금 145,168 / 환급률(계산 150.2% → 반올림 150 = PDF 150%)
            sl = [c for c in cards if c["company"] == "sunlife"][0]
            r10 = [r for r in sl["rows"] if r["year"] == 10][0]
            check("Sun Life 2년납 10년 해약환급금 $145,168", money(r10["sv"]) == 145168, r10)
            check("Sun Life 2년납 10년 환급률 반올림 = PDF 150%", int(math.floor(pct(r10["yield"]) + 0.5)) == 150, r10["yield"])

            # ---------- 2. AXA 단종 ----------
            disc = page.locator("#intlDisc")
            check("AXA 단종 접기 영역 존재", disc.count() == 1 and disc.is_visible())
            check("AXA 접힘 기본(open 아님)", disc.get_attribute("open") is None)
            check("AXA 단종 뱃지", "단종" in disc.locator("summary").inner_text(), disc.locator("summary").inner_text())
            disc.locator("summary").click()
            page.wait_for_timeout(200)
            axa = page.locator('#intlDiscGrid .intl-card[data-company="axa"]')
            check("AXA 단종 카드 1개", axa.count() == 1)
            check("AXA 회색 단종 스타일", "is-discontinued" in (axa.get_attribute("class") or ""), axa.get_attribute("class"))
            check("AXA 단종 배지 카드 안", axa.locator(".disc-badge").inner_text() == "단종")
            check("AXA 비교표 담기 버튼 없음", axa.locator("[data-add]").count() == 0)
            check("AXA 는 판매중 카드 그리드에 없음", page.locator('#intlGrid [data-company="axa"]').count() == 0)
            disc.locator("summary").click()
            page.wait_for_timeout(150)

            # ---------- 3. 전 조합 PDF 환급률 대조 (2·5년납 × 기준 3 × 시나리오 6) ----------
            checked_cells = 0
            mismatch = []
            for term in ["2", "5"]:
                set_term(page, term)
                cards = read_cards(page)
                check(f"{term}년납 카드 4종", [c["company"] for c in cards] == PRODUCTS, [c["company"] for c in cards])
                for basis in ["base", "prepayO", "prepayX"]:
                    set_basis(page, basis)
                    # 기준별 총 실납입액이 PDF 값과 같은지 (ratio 1)
                    for c in read_cards(page):
                        exp_paid = DATA["terms"][term]["paid"][c["company"]][basis]
                        if money(c["totalActual"]) != exp_paid:
                            check(f"{term}년납 {basis} {c['company']} 실납입액", False, (c["totalActual"], exp_paid))
                    for plan in PLANS:
                        set_plan(page, plan)
                        cards = read_cards(page)
                        for c in cards:
                            comp = c["company"]
                            fr = PDF_RATES[term][basis][comp]
                            for r in c["rows"]:
                                y = str(r["year"])
                                yv = pct(r["yield"])
                                if yv is None:
                                    continue
                                if plan == "none" or r["acc"] is None or r["acc"] == "-":
                                    pr = fr["surrender"].get(y)
                                else:
                                    pr = fr.get("withdrawals", {}).get(plan, {}).get(y)
                                if pr is None:
                                    continue
                                checked_cells += 1
                                if abs(yv - pr) > 0.51:
                                    mismatch.append((term, basis, plan, comp, y, r["yield"], pr))
                                # 합계 = 인출누적 + 잔여환급금 (비례 환산 전 PDF 원문 기준)
                                if plan != "none" and r["acc"] not in (None, "-") and r["total"] not in (None, "-"):
                                    if money(r["total"]) != money(r["acc"]) + money(r["sv"]):
                                        mismatch.append(("SUM", term, basis, plan, comp, y, r))
            check("PDF 인쇄 환급률 대조 셀 수 ≥ 700", checked_cells >= 700, checked_cells)
            check("PDF 인쇄 환급률 전부 일치(±0.5%p 반올림)", len(mismatch) == 0, mismatch[:5])
            print(f"  · PDF 환급률 대조 셀 {checked_cells}개")

            # ---------- 4. 대표 값 샘플 (PDF 원문) ----------
            set_term(page, "5")
            set_basis(page, "prepayO")
            set_plan(page, "5")
            cards = {c["company"]: c for c in read_cards(page)}
            check("5년납 선납O Sun Life 실납입액 $89,560", money(cards["sunlife"]["totalActual"]) == 89560, cards["sunlife"]["totalActual"])
            check("5년납 선납O CHUBB Blossom 실납입액 $83,338", money(cards["chubb_blossom"]["totalActual"]) == 83338, cards["chubb_blossom"]["totalActual"])
            sl = cards["sunlife"]
            check("5년납 5년차 말부터 연 인출 $5,000", money(sl["annualWithdrawal"]) == 5000, sl["annualWithdrawal"])
            row10 = [r for r in sl["rows"] if r["year"] == 10][0]
            check("5년납 Sun Life 10년 인출누적 $30,000", money(row10["acc"]) == 30000, row10["acc"])
            check("5년납 Sun Life 10년 잔여환급금 $96,195", money(row10["sv"]) == 96195, row10["sv"])
            check("5년납 Sun Life 10년 인출+잔여 $126,195", money(row10["total"]) == 126195, row10["total"])
            check("5년납 Sun Life 10년 환급률 반올림 = PDF 141%", int(math.floor(pct(row10["yield"]) + 0.5)) == 141, row10["yield"])
            gen = cards["generali"]
            row5 = [r for r in gen["rows"] if r["year"] == 5][0]
            check("5년납 Generali 5년차 인출총액 $5,000 · 잔여 $42,738 · 합계 $47,738",
                  (money(row5["acc"]), money(row5["sv"]), money(row5["total"])) == (5000, 42738, 47738), row5)
            set_plan(page, "25")
            cards = {c["company"]: c for c in read_cards(page)}
            g25 = cards["generali"]
            check("5년납 Generali 25년차 말부터 연 인출 $22,000", money(g25["annualWithdrawal"]) == 22000, g25["annualWithdrawal"])
            r25 = [r for r in g25["rows"] if r["year"] == 25][0]
            check("5년납 Generali 25년차 잔여 $371,446 · 합계 $393,446",
                  (money(r25["sv"]), money(r25["total"])) == (371446, 393446), r25)

            # 5년납 선납 X / 가입설계서 기준
            set_basis(page, "prepayX")
            cards = {c["company"]: c for c in read_cards(page)}
            check("5년납 선납X Sun Life 실납입액 $97,600", money(cards["sunlife"]["totalActual"]) == 97600, cards["sunlife"]["totalActual"])
            check("5년납 선납X CHUBB Blossom 실납입액 $90,000", money(cards["chubb_blossom"]["totalActual"]) == 90000, cards["chubb_blossom"]["totalActual"])
            set_basis(page, "base")
            cards = {c["company"]: c for c in read_cards(page)}
            for c in cards.values():
                check(f"5년납 가입설계서 기준 {c['company']} 실납입액 = 총보험료 $100,000", money(c["totalActual"]) == 100000, c["totalActual"])

            # 2년납 선납 O / 선납 X 실납입액
            set_term(page, "2")
            set_basis(page, "prepayO")
            set_plan(page, "none")
            cards = {c["company"]: c for c in read_cards(page)}
            exp2o = {"generali": 96031, "sunlife": 96619, "chubb_mc": 93821, "chubb_blossom": 91321}
            for k, v in exp2o.items():
                check(f"2년납 선납O {k} = ${v:,}", money(cards[k]["totalActual"]) == v, cards[k]["totalActual"])
            set_basis(page, "prepayX")
            cards = {c["company"]: c for c in read_cards(page)}
            exp2x = {"generali": 98000, "sunlife": 99000, "chubb_mc": 97500, "chubb_blossom": 95000}
            for k, v in exp2x.items():
                check(f"2년납 선납X {k} = ${v:,}", money(cards[k]["totalActual"]) == v, cards[k]["totalActual"])

            # ---------- 5. 비례 환산 (총보험료 $100,000 → $50,000 / $200,000) ----------
            set_term(page, "5")
            set_basis(page, "prepayO")
            set_plan(page, "5")
            set_premium(page, "100,000")
            base_cards = {c["company"]: c for c in read_cards(page)}
            set_premium(page, "50,000")
            half_cards = {c["company"]: c for c in read_cards(page)}
            set_premium(page, "200,000")
            dbl_cards = {c["company"]: c for c in read_cards(page)}
            set_premium(page, "100,000")

            for comp in PRODUCTS:
                b, h, d = base_cards[comp], half_cards[comp], dbl_cards[comp]
                check(f"비례 0.5× {comp} 총 실납입액", abs(money(h["totalActual"]) - money(b["totalActual"]) * 0.5) <= 1,
                      (b["totalActual"], h["totalActual"]))
                check(f"비례 2× {comp} 총 실납입액", abs(money(d["totalActual"]) - money(b["totalActual"]) * 2) <= 1,
                      (b["totalActual"], d["totalActual"]))
                check(f"비례 0.5× {comp} 연 인출액", abs(money(h["annualWithdrawal"]) - money(b["annualWithdrawal"]) * 0.5) <= 1,
                      (b["annualWithdrawal"], h["annualWithdrawal"]))
                check(f"비례 2× {comp} 연 인출액", abs(money(d["annualWithdrawal"]) - money(b["annualWithdrawal"]) * 2) <= 1,
                      (b["annualWithdrawal"], d["annualWithdrawal"]))
                for rb, rh, rd in zip(b["rows"], h["rows"], d["rows"]):
                    for k in ("acc", "sv", "total"):
                        if rb[k] in (None, "-"):
                            continue
                        check(f"비례 0.5× {comp} {rb['year']}년 {k}", abs(money(rh[k]) - money(rb[k]) * 0.5) <= 1,
                              (rb[k], rh[k]))
                        check(f"비례 2× {comp} {rb['year']}년 {k}", abs(money(rd[k]) - money(rb[k]) * 2) <= 1,
                              (rb[k], rd[k]))
                    check(f"비례 불변 {comp} {rb['year']}년 환급률", rb["yield"] == rh["yield"] == rd["yield"],
                          (rb["yield"], rh["yield"], rd["yield"]))
                    check(f"비례 불변 {comp} {rb['year']}년 IRR", rb["irr"] == rh["irr"] == rd["irr"],
                          (rb["irr"], rh["irr"], rd["irr"]))
                check(f"비례계수 표시 {comp} 0.5×", "×0.50" in (h["ratio"] or ""), h["ratio"])
                check(f"비례계수 표시 {comp} 2×", "×2.00" in (d["ratio"] or ""), d["ratio"])

            # 확정·손익분기점 금액도 같은 비율
            set_plan(page, "none")
            set_premium(page, "100,000")
            b0 = {c["company"]: c for c in read_cards(page)}
            set_premium(page, "200,000")
            d0 = {c["company"]: c for c in read_cards(page)}
            set_premium(page, "100,000")
            for comp in PRODUCTS:
                gb = b0[comp]["rows"][0]["g"]
                gd = d0[comp]["rows"][0]["g"]
                check(f"비례 2× {comp} 확정 해약환급금", abs(money(gd) - money(gb) * 2) <= 1, (gb, gd))
                be_b = b0[comp]["breakeven"]
                be_d = d0[comp]["breakeven"]
                amt_b = int(be_b.split("·")[1].replace("$", "").replace(",", "").strip())
                amt_d = int(be_d.split("·")[1].replace("$", "").replace(",", "").strip())
                check(f"비례 2× {comp} 총 손익분기점 금액", abs(amt_d - amt_b * 2) <= 1, (amt_b, amt_d))
                check(f"손익분기점 연차 불변 {comp}", be_b.split("·")[0].strip() == be_d.split("·")[0].strip(), (be_b, be_d))

            # ---------- 6. 역산 모드 ----------
            page.click('#intlMode [data-mode="reverse"]')
            page.wait_for_timeout(150)
            page.click('#intlRateMode [data-rate="manual"]')
            page.wait_for_timeout(150)
            page.fill("#intlRateManual", "1,350")
            page.dispatch_event("#intlRateManual", "input")
            page.wait_for_timeout(150)
            page.fill("#intlBudget", "100,000,000")
            page.dispatch_event("#intlBudget", "input")
            page.wait_for_timeout(200)
            target = 100000000 / 1350
            rc = {c["company"]: c for c in read_cards(page)}
            for comp in PRODUCTS:
                check(f"역산 {comp} 총 실납입액 = 예산 USD 환산", abs(money(rc[comp]["totalActual"]) - target) <= 1,
                      (rc[comp]["totalActual"], target))
                check(f"역산 {comp} 명목 총보험료 표시", rc[comp]["nominal"] not in (None, "$0"), rc[comp]["nominal"])
            # Sun Life 5년납 선납O: 총보험료 = target * 100000 / 89560
            exp_tp = target * 100000 / 89560
            check("역산 Sun Life 5년납 총보험료 역산값", abs(money(rc["sunlife"]["nominal"]) - exp_tp) <= 1,
                  (rc["sunlife"]["nominal"], exp_tp))
            page.screenshot(path=os.path.join(SHOT, "31-intl-2026q4-reverse.png"), full_page=True)
            page.click('#intlMode [data-mode="forward"]')
            page.wait_for_timeout(150)
            page.click('#intlRateMode [data-rate="auto"]')
            page.wait_for_timeout(150)

            # ---------- 7. 비교표에 담기 ----------
            set_premium(page, "100,000")
            set_plan(page, "5")
            page.click('#tabbar .tab[data-tab="compare"]')
            page.wait_for_timeout(200)
            # 기본 4개 선택 해제 후 탭 ② 상품 담기
            for _ in range(4):
                cb = page.locator("#planChips .chip input:checked")
                if cb.count() == 0:
                    break
                cb.first.click()
                page.wait_for_timeout(120)
            page.click('#tabbar .tab[data-tab="intl"]')
            page.wait_for_timeout(250)
            page.click('.intl-card[data-company="generali"] [data-add]')
            page.wait_for_timeout(400)
            check("탭② 상품 비교표 담기 토스트", "담았습니다" in page.locator("#toast").inner_text(), page.locator("#toast").inner_text())
            page.click('#tabbar .tab[data-tab="compare"]')
            page.wait_for_timeout(300)
            heads = [h.replace("\n", " ") for h in page.locator("#cmpTable thead .plan-head").all_inner_texts()]
            check("비교표에 Generali 담김", any("Generali" in h for h in heads), heads)
            plans = page.evaluate("window.__pensionApp.getState().plans")
            genp = [x for x in plans if x["sourceKey"].startswith("intl:generali:5:5")]
            check("비교표 Generali sourceKey = intl:generali:5:5", len(genp) == 1, [x["sourceKey"] for x in plans])
            if genp:
                gp = genp[0]
                check("비교표 5년 환급률 = 탭② 화면값", abs(gp["rates"]["y5"] - 54.0) < 0.15, gp["rates"])
                check("비교표 10년 환급률 = 탭② 화면값", abs(gp["rates"]["y10"] - 130.1) < 0.15, gp["rates"])
            page.click('#tabbar .tab[data-tab="intl"]')
            page.wait_for_timeout(250)

            # ---------- 8. 화면 저장 (desktop) ----------
            page.wait_for_timeout(2700)  # 토스트 사라진 뒤 캡처
            set_term(page, "5")
            set_basis(page, "prepayO")
            set_plan(page, "5")
            set_premium(page, "100,000")
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(DOCS, "intl-2026q4-desktop.png"), full_page=True)
            page.screenshot(path=os.path.join(SHOT, "30-intl-2026q4-desktop.png"), full_page=True)

            set_premium(page, "200,000")
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(DOCS, "intl-2026q4-scaled-200k.png"), full_page=True)
            page.screenshot(path=os.path.join(SHOT, "32-intl-2026q4-scaled-200k.png"), full_page=True)
            set_premium(page, "100,000")
            page.wait_for_timeout(150)

            check("데스크톱 콘솔/페이지 에러 0", len(errors) == 0, errors[:5])
            ctx.close()

            # ---------- 9. 모바일 390x844 ----------
            mctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
            mp = mctx.new_page()
            merrs = []
            mp.on("console", lambda m: merrs.append("console:" + m.type + ": " + m.text) if m.type == "error" else None)
            mp.on("pageerror", lambda e: merrs.append("pageerror: " + str(e)))
            mp.goto(BASE, wait_until="networkidle")
            mp.wait_for_timeout(600)
            mp.click('#tabbar .tab[data-tab="intl"]')
            mp.wait_for_timeout(500)
            check("모바일 탭② 가로 스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
                  mp.evaluate("document.documentElement.scrollWidth"))
            check("모바일 판매중 4종 카드", mp.locator("#intlGrid .intl-card").count() == 4)
            check("모바일 카드 1열", mp.evaluate("getComputedStyle(document.querySelector('#intlGrid')).gridTemplateColumns.split(' ').length") == 1)
            check("모바일 단종 접기 영역 표시", mp.locator("#intlDisc").is_visible())
            mp.locator("#intlDisc summary").click()
            mp.wait_for_timeout(250)
            check("모바일 AXA 단종 카드", mp.locator('#intlDiscGrid .intl-card[data-company="axa"]').count() == 1)
            mp.locator("#intlDisc summary").click()
            mp.wait_for_timeout(150)
            mp.click('#intlTerm [data-term="5"]')
            mp.wait_for_timeout(300)
            check("모바일 5년납에서도 판매중 4종", mp.locator("#intlGrid .intl-card").count() == 4)
            check("모바일 5년납 AXA 단종 영역 숨김", not mp.locator("#intlDisc").is_visible())
            mp.click('#intlTerm [data-term="2"]')
            mp.wait_for_timeout(250)
            mp.screenshot(path=os.path.join(DOCS, "intl-2026q4-mobile.png"), full_page=True)
            mp.screenshot(path=os.path.join(SHOT, "33-intl-2026q4-mobile.png"), full_page=True)
            check("모바일 콘솔/페이지 에러 0", len(merrs) == 0, merrs[:5])
            mctx.close()
            browser.close()
    finally:
        srv.terminate()

    print(f"\n통과 {passed}건 · 실패 {len(failed)}건")
    if failed:
        for name, detail in failed[:30]:
            print(" -", name, detail)
        sys.exit(1)


if __name__ == "__main__":
    main()
