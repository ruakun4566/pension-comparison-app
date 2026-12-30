"""연금·자산 통합 비교 웹앱 브라우저 검증 (Playwright headless chromium)

탭 1(국내 연금 비교) · 탭 2(해외 유배당 4사) · 탭 3(글로벌 자산 ITA)와
탭 간 연동(+ 비교표에 담기), A4 리포트 1장, 모바일 가로 스크롤, 콘솔 에러를 확인한다.

사용:
  LD_LIBRARY_PATH=/workspace/scratch/atk-libs/usr/lib/x86_64-linux-gnu \
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright python3 test/verify.py
"""
import json
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

PORT = 8765
LIVE = os.environ.get("VERIFY_URL", "").strip()
BASE = LIVE or f"http://127.0.0.1:{PORT}/index.html"
ROOT = "/workspace/work/pension-comparison-app"
SHOT = os.path.join(ROOT, "screenshots")
DOCS = os.path.join(ROOT, "docs")
os.makedirs(SHOT, exist_ok=True)
os.makedirs(DOCS, exist_ok=True)

PRESET = json.load(open(os.path.join(ROOT, "data", "presets.json"), encoding="utf-8"))
PROWS = PRESET["rows"]
P_OK = sum(1 for r in PROWS if r["status"] == "ok")
P_OK_KDB = sum(1 for r in PROWS if r["status"] == "ok" and r["company"] == "kdb")
P_NA_KDB = sum(1 for r in PROWS if r["status"] == "na" and r["company"] == "kdb")

# 탭 5(일시납) 데이터 — data/lumpsum-data.js 를 그대로 읽어 기대 행 수를 계산한다
LS = json.loads(open(os.path.join(ROOT, "data", "lumpsum-data.js"), encoding="utf-8")
                .read().split("window.LUMPSUM_DATA = ", 1)[1].rstrip().rstrip(";"))
LS_PRODUCTS = LS["products"]


def ls_group(p):
    if p["startYears"] is None or p["startYears"] == 0:
        return "etc"
    if p["company"].startswith("메트라이프") and p["startYears"] <= 3:
        return "metro3"
    if p["startYears"] <= 5:
        return "hybrid"
    return "etc"


LS_HYBRID = [p for p in LS_PRODUCTS if ls_group(p) == "hybrid"]
LS_METRO = [p for p in LS_PRODUCTS if ls_group(p) == "metro3"]
LS_ETC = [p for p in LS_PRODUCTS if ls_group(p) == "etc"]
LS_CARDS = len(LS["cards"])
LS_CH = LS["meta"].get("channelCounts", {})


def ls_in(p, ch):
    if ch == "all":
        return True
    if ch == "TM":
        return "TM" in p["channels"] or "기타" in p["channels"]
    return ch in p["channels"]


LS_MEM = [p for p in LS_PRODUCTS if ls_in(p, "대면")]
LS_MEM_H = [p for p in LS_MEM if ls_group(p) == "hybrid"]
LS_BANK = [p for p in LS_PRODUCTS if ls_in(p, "방카")]
LS_BANK_H = [p for p in LS_BANK if ls_group(p) == "hybrid"]
LS_TM = [p for p in LS_PRODUCTS if ls_in(p, "TM")]

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + ("  :: " + str(detail) if detail and not ok else ""))


def money_num(s):
    import re
    m = re.search(r"\$([\d,]+)", s or "")
    return int(m.group(1).replace(",", "")) if m else None


def txt(page, sel):
    return page.locator(sel).inner_text().strip()


def shot(page, path, full_page=True, tries=3):
    """수백 행짜리 표의 full_page 캡처는 가끔 실패한다. 몇 번 다시 시도하고, 계속 안 되면 화면만 찍는다."""
    for _ in range(tries):
        try:
            page.screenshot(path=path, full_page=full_page)
            return True
        except Exception:
            page.wait_for_timeout(500)
    try:
        page.screenshot(path=path, full_page=False)
    except Exception:
        return False
    return False


def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1440, "height": 950}, locale="ko-KR")
            page = ctx.new_page()
            page.on("console", lambda m: errors.append("console:" + m.type + ": " + m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
            page.on("dialog", lambda d: d.accept())

            page.goto(BASE, wait_until="networkidle")
            page.wait_for_timeout(700)

            # ============ 1. 탭 1 기본 ============
            check("title", "통합" in page.title(), page.title())
            check("탭 6개", page.locator("#tabbar .tab").count() == 6)
            check("기본 활성 탭 = 한눈에 비교", page.locator('#tabbar .tab[data-tab="compare"]').get_attribute("aria-selected") == "true")
            check("비교표 초기 4열", page.locator("#cmpTable thead .plan-head").count() == 4)
            check("비교표 15행", page.locator("#cmpTable tbody tr").count() == 15)
            check("막대 차트 렌더", page.locator("#chart rect").count() >= 20)
            check("범례 4개", page.locator("#legend .legend-item").count() == 4)
            check("배지 4", txt(page, "#tabCountBadge") == "4")
            first_amt = page.locator("#cmpTable tbody tr").nth(6).locator("td").first.inner_text().replace("\n", " ")
            check("10년 적립금 계산", "6,180만" in first_amt, first_amt)
            page.screenshot(path=os.path.join(SHOT, "01-tab1-desktop.png"), full_page=True)

            # ============ 2. 탭 전환 ============
            page.click('#tabbar .tab[data-tab="intl"]')
            page.wait_for_timeout(350)
            check("탭2 패널 표시", page.locator("#tab-intl").is_visible())
            check("탭2 진입 시 탭1 숨김", not page.locator("#tab-compare").is_visible())
            check("탭2 aria-selected", page.locator('#tabbar .tab[data-tab="intl"]').get_attribute("aria-selected") == "true")
            page.click('#tabbar .tab[data-tab="ita"]')
            page.wait_for_timeout(350)
            check("탭3 패널 표시", page.locator("#tab-ita").is_visible())
            check("탭3 진입 시 탭2 숨김", not page.locator("#tab-intl").is_visible())

            # ============ 3. 탭 2 : 해외 유배당 4종 (2026 4Q FAINBRIDGE) ============
            page.click('#tabbar .tab[data-tab="intl"]')
            page.wait_for_timeout(350)
            check("탭2 판매중 카드 4개(2년납)", page.locator("#intlGrid .intl-card").count() == 4)
            check("탭2 4종 구성",
                  page.eval_on_selector_all("#intlGrid .intl-card", "els => els.map(e => e.dataset.company)")
                  == ["generali", "sunlife", "chubb_mc", "chubb_blossom"],
                  page.eval_on_selector_all("#intlGrid .intl-card", "els => els.map(e => e.dataset.company)"))
            check("탭2 AXA는 단종 접기 영역",
                  page.locator('#intlGrid .intl-card[data-company="axa"]').count() == 0
                  and page.locator("#intlDisc").is_visible() and "단종" in txt(page, "#intlDisc summary"))
            check("Generali 2년납 선납O 총 실납입액 $96,031",
                  money_num(txt(page, '.intl-card[data-company="generali"] [data-k="totalActual"]')) == 96031)
            check("Generali 10년 해약환급금 $155,296",
                  money_num(txt(page, '.intl-card[data-company="generali"] [data-k="sv-10"]')) == 155296)
            check("Generali 10년 환급률 161.7%",
                  "161.7%" in txt(page, '.intl-card[data-company="generali"] [data-k="yield-10"]'))
            check("Generali 10년 IRR 표시",
                  "%" in txt(page, '.intl-card[data-company="generali"] [data-k="irr-10"]'))
            check("적용 기준 라벨",
                  "2026년 4Q FAINBRIDGE 기준 (총 $100,000 대비 비례 환산)" in txt(page, "#intlQuarterLabel"))
            check("2년납 거치 표 8행(5~80년)",
                  page.locator('.intl-card[data-company="chubb_mc"] .yield-table tbody tr').count() == 8)
            page.screenshot(path=os.path.join(SHOT, "02-tab2-4사.png"), full_page=True)

            # 실납입 기준 전환 — 선납 O → 선납 X → 가입설계서
            before = money_num(txt(page, '.intl-card[data-company="generali"] [data-k="totalActual"]'))
            page.click('#intlBasis [data-basis="prepayX"]')
            page.wait_for_timeout(300)
            after = money_num(txt(page, '.intl-card[data-company="generali"] [data-k="totalActual"]'))
            check("선납 X 전환 시 Generali 실납입액 $98,000", after == 98000 and after > before, (before, after))
            page.click('#intlBasis [data-basis="base"]')
            page.wait_for_timeout(300)
            check("가입설계서 기준 실납입액 = $100,000",
                  money_num(txt(page, '.intl-card[data-company="generali"] [data-k="totalActual"]')) == 100000)
            page.click('#intlBasis [data-basis="prepayO"]')
            page.wait_for_timeout(250)

            # 총 보험료 비례 환산 ($100,000 → $50,000 → $200,000)
            page.fill("#intlPremium", "50,000")
            page.dispatch_event("#intlPremium", "input")
            page.wait_for_timeout(300)
            check("총보험료 50% → 실납입액 절반($48,016)",
                  money_num(txt(page, '.intl-card[data-company="generali"] [data-k="totalActual"]')) == 48016)
            check("총보험료 50% → 10년 해약환급금 절반($77,648)",
                  money_num(txt(page, '.intl-card[data-company="generali"] [data-k="sv-10"]')) == 77648)
            check("총보험료 50% → 환급률 불변(161.7%)",
                  "161.7%" in txt(page, '.intl-card[data-company="generali"] [data-k="yield-10"]'))
            page.fill("#intlPremium", "200,000")
            page.dispatch_event("#intlPremium", "input")
            page.wait_for_timeout(300)
            check("총보험료 200% → 실납입액 2배($192,062)",
                  money_num(txt(page, '.intl-card[data-company="generali"] [data-k="totalActual"]')) == 192062)
            check("비례계수 ×2.00 표시", "×2.00" in txt(page, "#intlRatioLabel"))
            page.fill("#intlPremium", "100,000")
            page.dispatch_event("#intlPremium", "input")
            page.wait_for_timeout(300)

            # 5년납 → 판매중 4종 유지(단종 AXA 영역 숨김)
            page.click('#intlTerm [data-term="5"]')
            page.wait_for_timeout(350)
            check("5년납 판매중 카드 4개", page.locator("#intlGrid .intl-card").count() == 4)
            check("5년납 AXA 단종 영역 숨김", not page.locator("#intlDisc").is_visible())
            check("5년납 Generali 선납O 실납입액 $88,585",
                  money_num(txt(page, '.intl-card[data-company="generali"] [data-k="totalActual"]')) == 88585)
            check("5년납 5년차 말부터 인출 옵션",
                  "5년차 말부터" in page.locator('#intlWithdrawal option[value="5"]').inner_text())
            page.select_option("#intlWithdrawal", "5")
            page.wait_for_timeout(300)
            check("5년납 Sun Life 10년 인출누적 $30,000",
                  money_num(txt(page, '.intl-card[data-company="sunlife"] [data-k="acc-10"]')) == 30000)
            check("5년납 Sun Life 10년 잔여환급금 $96,195",
                  money_num(txt(page, '.intl-card[data-company="sunlife"] [data-k="sv-10"]')) == 96195)
            page.select_option("#intlWithdrawal", "none")
            page.wait_for_timeout(250)

            # 역산
            page.click('#intlMode [data-mode="reverse"]')
            page.click('#intlRateMode [data-rate="manual"]')
            page.fill("#intlRateManual", "1,350")
            page.dispatch_event("#intlRateManual", "input")
            page.fill("#intlBudget", "200,000,000")
            page.dispatch_event("#intlBudget", "input")
            page.wait_for_timeout(400)
            check("역산 요약 라벨", "목표 총 실납입액" in txt(page, "#intlSummaryLabel"))
            check("역산 예산 → USD 환산", "148,148" in txt(page, "#intlSummaryValue").replace("$", ""))
            check("역산 시 총보험료 입력 숨김", not page.locator("#intlPremiumWrap").is_visible())
            check("역산 카드에 명목 총보험료",
                  page.locator('.intl-card[data-company="generali"] [data-k="nominal"]').count() == 1)
            page.screenshot(path=os.path.join(SHOT, "03-tab2-역산.png"), full_page=True)

            # 정산·2년납·자동환율로 복귀
            page.click('#intlMode [data-mode="forward"]')
            page.click('#intlTerm [data-term="2"]')
            page.click('#intlRateMode [data-rate="auto"]')
            page.fill("#intlPremium", "100,000")
            page.dispatch_event("#intlPremium", "input")
            page.wait_for_timeout(400)

            # ============ 4. 단종 AXA · 구 프로모션 모달 제거 ============
            check("분기 프로모션 모달 제거",
                  page.locator("#promoDialog").count() == 0 and page.locator("#intlQuarterBtn").count() == 0)
            page.locator("#intlDisc summary").click()
            page.wait_for_timeout(250)
            check("AXA 단종 카드 표시",
                  page.locator('#intlDiscGrid .intl-card[data-company="axa"]').count() == 1
                  and page.locator('#intlDiscGrid .disc-badge').inner_text() == "단종")
            check("AXA 단종 카드는 비교표 담기 제외", page.locator('#intlDiscGrid [data-add]').count() == 0)
            page.locator("#intlDisc summary").click()
            page.wait_for_timeout(200)

            # ============ 5. 비교표에 담기 ============
            page.click('.intl-card[data-company="generali"] [data-add]')
            page.wait_for_timeout(500)
            toast_txt = txt(page, "#toast")
            check("4개 초과 시 안내 토스트", "가득" in toast_txt, toast_txt)
            check("배지 그대로 4", txt(page, "#tabCountBadge") == "4")

            page.click('#tabbar .tab[data-tab="compare"]')
            page.wait_for_timeout(300)
            page.locator("#planChips .chip input:checked").nth(0).click()
            page.locator("#planChips .chip input:checked").nth(0).click()
            page.wait_for_timeout(300)
            check("2개 선택으로 축소", page.locator("#planChips .chip input:checked").count() == 2)

            page.click('#tabbar .tab[data-tab="intl"]')
            page.wait_for_timeout(300)
            page.click('.intl-card[data-company="generali"] [data-add]')
            page.wait_for_timeout(500)
            check("자리 생기면 담김", "3/4" in txt(page, "#toast"), txt(page, "#toast"))
            page.click('#tabbar .tab[data-tab="compare"]')
            page.wait_for_timeout(400)
            heads = page.locator("#cmpTable thead .plan-head").all_inner_texts()
            check("비교표에 Generali 추가", any("Generali" in h for h in heads), heads)
            check("배지 3", txt(page, "#tabCountBadge") == "3")
            page.screenshot(path=os.path.join(SHOT, "04-탭2-담기-후-비교표.png"), full_page=True)

            # ============ 6. 탭 3 : ITA 계산 ============
            page.click('#tabbar .tab[data-tab="ita"]')
            page.wait_for_timeout(400)
            check("ITA 10년 표 11행", page.locator("#itaTable tbody tr").count() == 11)
            check("ITA 10년 FV $102,422",
                  money_num(txt(page, '#itaTable tr[data-year="10"] [data-k="fv"]')) == 102422)
            check("ITA 최소보증 카드", "최소보증" in txt(page, "#itaSummary"))
            check("ITA 차트 라인 2개", page.locator("#itaChart polyline").count() == 2)
            page.screenshot(path=os.path.join(SHOT, "05-tab3-ITA.png"), full_page=True)

            page.click('#itaPresets [data-rate="7"]')
            page.wait_for_timeout(300)
            check("프리셋 7% 반영", page.input_value("#itaRateInput") in ("7", "7.0"))
            fv7 = money_num(txt(page, '#itaTable tr[data-year="10"] [data-k="fv"]'))
            check("7%에서 FV 감소", fv7 < 102422, fv7)
            page.click('#itaPresets [data-rate="10"]')
            page.wait_for_timeout(250)

            page.click('#itaProduct [data-product="evo"]')
            page.wait_for_timeout(350)
            check("EVO 납입기간 4종", page.locator("#itaTerms .seg-btn").count() == 4)
            check("EVO 최소 $100 안내", "$100" in txt(page, "#itaMinHint"))
            check("EVO 최소보증 없음 안내", "최소보증이 없습니다" in txt(page, "#itaGuarantee"))
            page.fill("#itaUsd", "10")
            page.dispatch_event("#itaUsd", "input")
            page.wait_for_timeout(350)
            check("최소금액 미달 경고", page.locator("#itaError").is_visible() and "$100" in txt(page, "#itaError"))
            page.screenshot(path=os.path.join(SHOT, "06-tab3-최소금액-경고.png"))

            page.click('#itaQuick [data-amt="300"]')
            page.wait_for_timeout(350)
            check("빠른 금액 $300", page.input_value("#itaUsd").replace(",", "") == "300")
            check("경고 해제", not page.locator("#itaError").is_visible())
            check("원화 자동 환산", int(page.input_value("#itaKrw").replace(",", "")) > 300000, page.input_value("#itaKrw"))

            page.click('#itaTerms [data-term="20"]')
            page.wait_for_timeout(300)
            check("EVO 20년 표 20행", page.locator("#itaTable tbody tr").count() == 20)
            page.click('#itaAdd')
            page.wait_for_timeout(500)
            check("ITA 비교표 담기", "4/4" in txt(page, "#toast"), txt(page, "#toast"))
            page.screenshot(path=os.path.join(SHOT, "07-tab3-담기.png"))

            # 5번째는 가득 참 안내
            page.click('#tabbar .tab[data-tab="intl"]')
            page.wait_for_timeout(300)
            page.click('.intl-card[data-company="chubb_mc"] [data-add]')
            page.wait_for_timeout(450)
            check("5번째 담기 시 가득 참 토스트", "가득" in txt(page, "#toast"), txt(page, "#toast"))

            # ============ 7. 탭 1에 반영된 ITA 상품 확인 ============
            page.click('#tabbar .tab[data-tab="compare"]')
            page.wait_for_timeout(400)
            heads = page.locator("#cmpTable thead .plan-head").all_inner_texts()
            check("비교표에 ITA 추가", any("ITA" in h for h in heads), heads)
            body = page.locator("#cmpTable tbody").inner_text()
            check("ITA는 월 수령액 —", "연금 미개시" in body)
            page.screenshot(path=os.path.join(SHOT, "08-탭1-통합-비교표.png"), full_page=True)

            # ============ 8. 저장(localStorage) 유지 ============
            page.evaluate("""() => {
                localStorage.removeItem('ddp-intl-v2');
                localStorage.setItem('ddp-intl-v1', JSON.stringify({mode:'forward',term:5,premium:150000,budget:100000000,prepay:false,withdrawal:'20yr',rateMode:'auto',rateManual:1350,year:2026,quarter:4}));
                localStorage.setItem('ddp-ita-v1', JSON.stringify({product:'evo',term:25,monthlyUSD:200,targetRate:15}));
                localStorage.setItem('ddp-lumpsum-v1', JSON.stringify({principal:200000000,joinAge:52,start:'s3',pick:'ls36',filter:'metro3',channel:'방카'}));
            }""")
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(600)
            check("새로고침 후 탭1 기본", page.locator("#tab-compare").is_visible())
            st2 = page.evaluate("window.__intlTab.state()")
            check("탭2 구버전(ddp-intl-v1) 설정 이전 복원",
                  st2["term"] == 5 and st2["totalPremium"] == 750000 and st2["basis"] == "prepayX"
                  and st2["withdrawal"] == "20", st2)
            st3 = page.evaluate("window.__itaTab.state()")
            check("탭3 설정 복원", st3["product"] == "evo" and st3["term"] == 25 and st3["targetRate"] == 15, st3)
            st5 = page.evaluate("window.__lumpsumTab.state()")
            check("탭5 설정 복원(원금·나이·개시·기준상품·필터·판매채널)",
                  st5["principal"] == 200000000 and st5["joinAge"] == 52 and st5["start"] == "s3"
                  and st5["pick"] == "ls36" and st5["filter"] == "metro3" and st5["channel"] == "방카", st5)
            page.click('#tabbar .tab[data-tab="intl"]')
            page.wait_for_timeout(400)
            check("복원된 탭2 5년납 판매중 4종", page.locator("#intlGrid .intl-card").count() == 4)

            # ============ 8b. 탭 4 : 국내 3사 대표 프리셋 ============
            page.click('#tabbar .tab[data-tab="preset"]')
            page.wait_for_timeout(500)
            check("탭4 패널 표시", page.locator("#tab-preset").is_visible())
            check(f"탭4 실측 행 {P_OK}건", page.locator("#presetTableWrap tbody tr").count() == P_OK,
                  page.locator("#presetTableWrap tbody tr").count())
            heads4 = page.locator("#presetTableWrap thead th").all_inner_texts()
            check("탭4 수령액 열 존재(값 있는 행 있음)", "예상 연 수령액" in heads4, heads4)
            check("탭4 카카오 배지", page.locator(".kakao-card-actions a").count() == 2)
            check("탭4 카카오 홈 링크", "pf.kakao.com/_QZdWX" in page.locator('.kakao-card-actions a[data-kakao="home"]').get_attribute("href"))
            check("탭4 카카오 1:1채팅 링크", "/chat" in page.locator('.kakao-card-actions a[data-kakao="chat"]').get_attribute("href"))
            check("플로팅 카카오 배지", page.locator("#kakaoFloat").is_visible())
            check("보험사 규칙 카드 3개", page.locator("#presetRules .rule-card").count() == 3,
                  page.locator("#presetRules .rule-card").count())
            # 회사 필터 + 불가 표시
            page.select_option("#presetCompany", "kdb")
            page.wait_for_timeout(250)
            check(f"KDB 실측 필터 {P_OK_KDB}건", page.locator("#presetTableWrap tbody tr").count() == P_OK_KDB,
                  page.locator("#presetTableWrap tbody tr").count())
            page.select_option("#presetStatus", "na")
            page.wait_for_timeout(250)
            check(f"KDB 불가 {P_NA_KDB}건", page.locator("#presetTableWrap tbody tr").count() == P_NA_KDB,
                  page.locator("#presetTableWrap tbody tr").count())
            na_txt = page.locator("#presetTableWrap tbody").inner_text()
            check("불가 사유 노출", "보험나이+납입기간+5" in na_txt, na_txt[:120])
            heads_na = page.locator("#presetTableWrap thead th").all_inner_texts()
            check("불가만 볼 때 수령액 열 자체가 사라짐", "예상 연 수령액" not in heads_na, heads_na)
            page.select_option("#presetCompany", "all")
            page.select_option("#presetStatus", "all")
            page.wait_for_timeout(300)
            # 1,000행이 넘는 전체 표는 full_page 캡처가 실패하므로 기본 화면(실측만)으로 되돌려 캡처
            page.select_option("#presetStatus", "ok")
            page.wait_for_timeout(300)
            shot(page, os.path.join(SHOT, "16-tab4-프리셋.png"))

            # ============ 8c. 탭 5 : 일시납 연금 비교 ============
            page.click('#tabbar .tab[data-tab="lumpsum"]')
            page.wait_for_timeout(500)
            # 앞 단계에서 저장해 둔 탭5 설정(2억·52세·3년차·방카)을 기본값으로 돌린다
            page.fill("#lsJoinAge", "46")
            page.dispatch_event("#lsJoinAge", "input")
            page.fill("#lsPrincipal", "100,000,000")
            page.dispatch_event("#lsPrincipal", "input")
            page.click('#lsChannel [data-channel="대면"]')
            page.click('#lsStart [data-start="s5"]')
            page.select_option("#lsPick", "ls19")
            page.click('#lsFilter [data-filter="hybrid"]')
            page.wait_for_timeout(500)
            check("탭5 패널 표시", page.locator("#tab-lumpsum").is_visible())
            check("탭5 aria-selected", page.locator('#tabbar .tab[data-tab="lumpsum"]').get_attribute("aria-selected") == "true")
            check("탭5 진입 시 탭4 숨김", not page.locator("#tab-preset").is_visible())

            # --- 판매채널 설정 ---
            ch_txt = [t.strip() for t in page.locator("#lsChannel .seg-btn").all_inner_texts()]
            check("탭5 판매채널 버튼 5개", page.locator("#lsChannel .seg-btn").count() == 5, ch_txt)
            check("탭5 판매채널 총계(98)", "98" in ch_txt[0], ch_txt)
            check(f"탭5 설계사 대면 {LS_CH.get('대면')}종 표시", f"{LS_CH['대면']}" in ch_txt[1], ch_txt)
            check(f"탭5 방카 {LS_CH.get('방카')}종 표시", f"{LS_CH['방카']}" in ch_txt[2], ch_txt)
            check(f"탭5 CM {LS_CH.get('CM')}종 표시", f"{LS_CH['CM']}" in ch_txt[3], ch_txt)
            check("탭5 기본 채널 = 설계사 대면", page.evaluate("window.__lumpsumTab.state()")["channel"] == "대면")
            check("탭5 채널 활성 표시", page.locator('#lsChannel .seg-btn[data-channel="대면"]').get_attribute("class").find("is-on") >= 0)
            check("탭5 채널 설명", "설계사 대면" in txt(page, "#lsChannelNote") and "공시실 판매채널" in txt(page, "#lsChannelNote"),
                  txt(page, "#lsChannelNote")[:120])
            check("탭5 요약에 판매채널", "판매채널" in txt(page, "#lsSummary") and "설계사 대면" in txt(page, "#lsSummary"))

            # --- 주력 카드 (채널 반영) ---
            check("탭5 대면 주력 카드 4개", page.locator(".ls-card").count() == 4,
                  page.locator(".ls-card").count())
            card_ids = [page.locator(".ls-card").nth(i).get_attribute("data-id") for i in range(page.locator(".ls-card").count())]
            check("탭5 대면 카드 = 한화·동양·신한·삼성", set(card_ids) == {"ls45", "ls19", "ls30", "ls10"}, card_ids)
            check("탭5 대면 카드에 방카 전용 KB 없음", "ls36" not in card_ids, card_ids)
            check("탭5 카드에 채널 표기", "대면" in page.locator('.ls-card[data-id="ls19"]').inner_text())
            sm = txt(page, "#lsSummary")
            check("탭5 요약 1억 → 5년 적립 1억 2,745만원", "1억 2,745만원" in sm, sm)
            check("탭5 한화 5년차 월 395,095원", "395,095원" in sm, sm)
            check("탭5 5년차 과세 423만원", "423만원" in sm and "15.4%" in sm, sm)
            hwa = page.locator('.ls-card[data-id="ls19"]').inner_text()
            check("탭5 한화 카드 127.45%·인출 50%", "127.45%" in hwa and "50%" in hwa, hwa)
            check("탭5 한화 카드 공시 환산 배지", "공시 환산" in hwa)
            sam = page.locator('.ls-card[data-id="ls10"]').inner_text()
            check("탭5 삼성 플래티넘(대면) 5년 시점 보증형 표기", "최저계약자적립액 보증형" in sam, sam)

            # --- 비교표 (채널 × 개시 조건) ---
            check(f"탭5 대면 5년차 개시 표 {len(LS_MEM_H)}+1행",
                  page.locator("#lsTableWrap tbody tr").count() == len(LS_MEM_H) + 1,
                  page.locator("#lsTableWrap tbody tr").count())
            check("탭5 표 그룹 머리글", page.locator("#lsTableWrap .ls-group-row").count() == 1)
            heads5 = page.locator("#lsTableWrap thead th").all_inner_texts()
            check("탭5 표 열 구성", all(k in heads5 for k in ("5년 확정이율", "예상 월 연금", "근거", "개시 가능")), heads5)
            tbl = page.locator("#lsTableWrap tbody").inner_text()
            check("탭5 표에 대면+방카 병기", "대면+방카" in tbl, tbl[:160])
            check("탭5 표에 방카 전용 KB 없음", "KB 하이브리드" not in tbl)
            fl = [t.strip() for t in page.locator("#lsFilter .seg-btn").all_inner_texts()]
            check(f"탭5 필터 라벨이 채널 안 건수({len(LS_MEM)}종)",
                  f"전체 {len(LS_MEM)}종" in fl[0] and f"5년차 개시 {len(LS_MEM_H)}" in fl[1], fl)
            check("탭5 대면 3년차 개시 0종", "3년차 개시 0" in fl[2], fl)

            # 세제 카드
            tax = txt(page, "#lsTax")
            check("탭5 세제 카드 과세/비과세", "이자소득세" in tax and "전액 비과세" in tax, tax[:200])
            check("탭5 세제 비과세 0원", "0원" in tax)
            check("탭5 중도인출 vs 해지 안내", "과세이연" in tax and "해지 = 즉시 과세" in tax)
            wd = txt(page, "#lsWithdraw")
            check("탭5 중도인출 50% = 6,373만원", "6,373만원" in wd, wd[:160])
            check("탭5 해지 세후 1억 2,322만원", "1억 2,322만원" in wd, wd[:200])
            # 탭 ①과 나란히 비교
            check("탭5 탭① 비교 행 5개(기준+4)", page.locator("#lsVsWrap tbody tr").count() == 5,
                  page.locator("#lsVsWrap tbody tr").count())
            check("탭5 비교 기준행 강조", page.locator("#lsVsWrap tr.is-mine").count() == 1)
            vs_heads = page.locator("#lsVsWrap thead th").all_inner_texts()
            check("탭5 비교표 환급률·세제 열", "개시 환급률" in vs_heads and "세제·특징" in vs_heads, vs_heads)
            check("탭5 비교표 일시납 환급률 127.5%", "127.5%" in page.locator("#lsVsWrap tr.is-mine").inner_text(),
                  page.locator("#lsVsWrap tr.is-mine").inner_text())
            check("탭5 비교 요약", "배" in txt(page, "#lsVsNote"), txt(page, "#lsVsNote")[:120])
            # 보험사별 조건 + 판매채널 카드
            check("탭5 보험사 조건 카드 5개(판매채널 포함)", page.locator("#lsRules .rule-card").count() == 5,
                  page.locator("#lsRules .rule-card").count())
            rules_txt = txt(page, "#lsRules")
            check("탭5 판매채널 카드에 대면·방카 수치", "판매채널 — 설계사 대면" in rules_txt and "방카" in rules_txt)
            check("탭5 판매채널 카드에 3년차 없음 안내", "대면 채널에는 3년차 개시 상품이 없습니다" in rules_txt)
            # 전체 98종
            page.click("#tab-lumpsum details.adv > summary")
            page.wait_for_timeout(300)
            check("탭5 전체 98종 표", page.locator("#lsAllWrap tbody tr").count() == len(LS_PRODUCTS),
                  page.locator("#lsAllWrap tbody tr").count())
            check("탭5 전체 표 채널 병기", "대면+방카+기타" in page.locator("#lsAllWrap tbody").inner_text())
            page.screenshot(path=os.path.join(SHOT, "18-tab5-일시납.png"), full_page=True)

            # --- 판매채널 전환 ---
            page.click('#lsChannel [data-channel="방카"]')
            page.wait_for_timeout(450)
            check("탭5 방카 전환 카드 8개", page.locator(".ls-card").count() == 8, page.locator(".ls-card").count())
            check("탭5 방카 전환 시 KB 카드 등장", page.locator('.ls-card[data-id="ls36"]').count() == 1)
            check(f"탭5 방카 5년차 표 {len(LS_BANK_H)}+1행",
                  page.locator("#lsTableWrap tbody tr").count() == len(LS_BANK_H) + 1,
                  page.locator("#lsTableWrap tbody tr").count())
            check("탭5 방카 기준상품 유지(한화, 공용 채널)", page.evaluate("window.__lumpsumTab.state()")["pick"] == "ls19")
            page.screenshot(path=os.path.join(SHOT, "21-tab5-방카채널.png"), full_page=True)

            page.click('#lsChannel [data-channel="CM"]')
            page.wait_for_timeout(450)
            check("탭5 CM 전환 카드 4개", page.locator(".ls-card").count() == 4, page.locator(".ls-card").count())
            check("탭5 CM 전환 시 기준상품 자동 교체", page.evaluate("window.__lumpsumTab.state()")["pick"] in
                  [p["id"] for p in LS_PRODUCTS if ls_in(p, "CM")], page.evaluate("window.__lumpsumTab.state()")["pick"])
            check("탭5 CM 전환 시 삼성 한번에내는 카드", page.locator('.ls-card[data-id="ls13"]').count() == 1)
            page.screenshot(path=os.path.join(SHOT, "22-tab5-CM채널.png"), full_page=True)

            page.click('#lsChannel [data-channel="TM"]')
            page.wait_for_timeout(350)
            check(f"탭5 TM·기타 전환 {len(LS_TM)}종 · 안내 문구",
                  page.locator("#lsTableWrap tbody tr").count() >= 1 and
                  f"{len(LS_TM)}종" in txt(page, "#lsChannelNote"), txt(page, "#lsChannelNote")[:80])
            page.click('#lsChannel [data-channel="all"]')
            page.wait_for_timeout(350)
            check(f"탭5 전체 채널 카드 {LS_CARDS}개", page.locator(".ls-card").count() == LS_CARDS,
                  page.locator(".ls-card").count())
            check(f"탭5 전체 채널 5년차 표 {len(LS_HYBRID)}+1행",
                  page.locator("#lsTableWrap tbody tr").count() == len(LS_HYBRID) + 1,
                  page.locator("#lsTableWrap tbody tr").count())

            # 대면으로 복귀 후 조건별 검증
            page.click('#lsChannel [data-channel="대면"]')
            page.wait_for_timeout(350)
            page.select_option("#lsPick", "ls19")
            page.wait_for_timeout(250)
            # 개시 시점 바꾸기 — 3년차
            page.click('#lsStart [data-start="s3"]')
            page.wait_for_timeout(400)
            check("탭5 3년차 카드 4개 유지", page.locator(".ls-card").count() == 4)
            check("탭5 3년차 대면 4개 모두 개시 불가", page.locator(".ls-card .ls-hero.is-none").count() == 4,
                  page.locator(".ls-card .ls-hero.is-none").count())
            check("탭5 3년차 안내에 채널 한계 명시", "3년차 개시 상품이 없습니다" in txt(page, "#lsStartNote"),
                  txt(page, "#lsStartNote"))
            page.click('#lsFilter [data-filter="metro3"]')
            page.wait_for_timeout(300)
            check("탭5 대면 3년차 필터 = 빈 안내", "이 조건에 해당하는 상품이 없습니다" in txt(page, "#lsTableWrap"))
            page.click('#lsFilter [data-filter="hybrid"]')
            page.wait_for_timeout(250)
            page.screenshot(path=os.path.join(SHOT, "19-tab5-3년차.png"), full_page=True)
            # 55세 이후 — 비과세
            page.click('#lsStart [data-start="s55"]')
            page.wait_for_timeout(400)
            check("탭5 만 55세 비과세 요약", "비과세" in txt(page, "#lsSummary") and "0원" in txt(page, "#lsSummary"),
                  txt(page, "#lsSummary"))
            # 10년차 — 5년 적립액 기준
            page.click('#lsStart [data-start="s10"]')
            page.wait_for_timeout(400)
            check("탭5 10년차 한화 카드 473,689원",
                  "473,689원" in page.locator('.ls-card[data-id="ls19"]').inner_text(),
                  page.locator('.ls-card[data-id="ls19"]').inner_text())
            # 원금 바꾸기 — 5,000만원
            page.click('#lsStart [data-start="s5"]')
            page.wait_for_timeout(300)
            page.fill("#lsPrincipal", "50,000,000")
            page.dispatch_event("#lsPrincipal", "input")
            page.wait_for_timeout(400)
            check("탭5 원금 5,000만 → 적립 6,373만원",
                  "6,373만원" in txt(page, "#lsSummary"), txt(page, "#lsSummary"))
            check("탭5 원금 변경 시 카드 갱신",
                  "197,548원" in page.locator('.ls-card[data-id="ls19"]').inner_text(),
                  page.locator('.ls-card[data-id="ls19"]').inner_text())
            page.fill("#lsPrincipal", "100,000,000")
            page.dispatch_event("#lsPrincipal", "input")
            page.wait_for_timeout(300)
            page.click('#lsFilter [data-filter="all"]')
            page.wait_for_timeout(350)
            mem_groups = len({ls_group(p) for p in LS_MEM})
            check(f"탭5 대면 전체 {len(LS_MEM)}종+{mem_groups}그룹",
                  page.locator("#lsTableWrap tbody tr").count() == len(LS_MEM) + mem_groups,
                  page.locator("#lsTableWrap tbody tr").count())
            page.click('#lsFilter [data-filter="hybrid"]')
            page.wait_for_timeout(250)

            # ============ 8d. 탭 6 : 국내 매월 적립형 연금 ============
            page.click('#tabbar .tab[data-tab="monthly"]')
            page.wait_for_timeout(500)
            # 기준 사이트와 같은 조건으로 맞춘다 (1981-11-11 · 남 · 월 100만 · 10년납 · 65세 개시)
            page.fill("#moDob", "1981-11-11")
            page.dispatch_event("#moDob", "change")
            page.click('#moGender [data-gender="남자"]')
            page.click('#moQuickMonthly [data-monthly="1000000"]')
            page.click('#moQuickPay [data-pay="10"]')
            page.click('#moQuickStart [data-start="65"]')
            page.wait_for_timeout(500)
            check("탭6 패널 표시", page.locator("#tab-monthly").is_visible())
            check("탭6 aria-selected", page.locator('#tabbar .tab[data-tab="monthly"]').get_attribute("aria-selected") == "true")
            check("탭6 진입 시 탭5 숨김", not page.locator("#tab-lumpsum").is_visible())
            sm6 = txt(page, "#moSummary").replace("\n", " ")
            check("탭6 요약 — 보험나이 45세", "45세" in sm6, sm6[:80])
            check("탭6 요약 — 총 납입 120,000,000원", "120,000,000원" in sm6, sm6[:120])
            check("탭6 요약 — 개시까지 20년 · 거치 10년", "20년" in sm6 and "10년" in sm6, sm6[:140])
            check("탭6 요약 — 1·2금리 적용기간 10년 / 0년", "10년 / 0년" in sm6, sm6)
            # 개시 예정일은 화면 기준일(#moToday) + 개시까지 남은년수(20년)로 계산되므로
            # 실행 날짜에 따라 달라진다(고정 문자열로 두면 매일 실패).
            _t6 = txt(page, "#moToday").strip().split("-")
            _exp6 = "%04d-%s-%s" % (int(_t6[0]) + 20, _t6[1], _t6[2])
            check("탭6 요약 — 개시 예정일", _exp6 in sm6, sm6)
            check("탭6 빠른 버튼 — 월납 4·납기 6·개시 5",
                  page.locator("#moQuickMonthly .mo-quick").count() == 4 and
                  page.locator("#moQuickPay .mo-quick").count() == 6 and
                  page.locator("#moQuickStart .mo-quick").count() == 5)

            # --- 추천 TOP 3 / 차트 ---
            check("탭6 TOP 3카드", page.locator(".mo-top-card").count() == 3, page.locator(".mo-top-card").count())
            top6 = txt(page, "#moTop3")
            check("탭6 1위 IBK 월 1,371,627원", "IBK" in top6 and "1,371,627원" in top6, top6[:120])
            check("탭6 2위 IM마스터PRO 1,253,787원", "IM마스터PRO" in top6 and "1,253,787원" in top6)
            check("탭6 3위 KDB비변액 1,158,712원", "KDB비변액" in top6 and "1,158,712원" in top6)
            check("탭6 막대 9개", page.locator(".mo-bar-row").count() == 9)
            check("탭6 막대 미충족 2개", page.locator(".mo-bar-none").count() == 2)
            check("탭6 차트 부제 65세·남자", "65세 개시" in txt(page, "#moChartSub") and "남자" in txt(page, "#moChartSub"))

            # --- 상세 비교표 (요율 엔진이 기준 사이트와 같은지) ---
            check("탭6 상세표 20행", page.locator("#moTable tbody tr").count() == 20,
                  page.locator("#moTable tbody tr").count())
            heads6 = page.locator("#moTable thead th").all_inner_texts()
            check("탭6 상세표 9개 보험사", len(heads6) == 10, heads6)
            check("탭6 1위 열 1개", page.locator("#moTable th.is-top").count() == 1)
            res6 = {r["id"]: r for r in page.evaluate("window.__monthlyTab.results()")}
            check("탭6 IBK 연금기준액 264,400,000원", res6["ibk"]["pensionBase"] == 264400000, res6["ibk"])
            check("탭6 IBK 년 수령액 16,271,811원", round(res6["ibk"]["annual"]) == 16271811, res6["ibk"]["annual"])
            check("탭6 IBK 월 1,371,627원", round(res6["ibk"]["monthlyPay"]) == 1371627, res6["ibk"]["monthlyPay"])
            check("탭6 IBK 적립률 220.3%", abs(res6["ibk"]["accumRate"] - 220.3333) < 0.01, res6["ibk"]["accumRate"])
            check("탭6 KDB 월 1,128,985원", round(res6["kdb"]["monthlyPay"]) == 1128985, res6["kdb"]["monthlyPay"])
            check("탭6 IM마스터 월 1,253,787원(절사)", res6["im_master"]["monthlyPay"] == 1253787, res6["im_master"]["monthlyPay"])
            check("탭6 KDB비변액 · 신한 · IM세이프 · KB 월액",
                  round(res6["kdb_nonvar"]["monthlyPay"]) == 1158712 and
                  round(res6["shinhan"]["monthlyPay"]) == 801362 and
                  round(res6["im_safe"]["monthlyPay"]) == 1078022 and
                  round(res6["kb"]["monthlyPay"]) == 846159,
                  [res6[k]["monthlyPay"] for k in ("kdb_nonvar", "shinhan", "im_safe", "kb")])
            check("탭6 IM트래블 가입조건 미충족", not res6["im_travel"]["valid"] and "5·7년납" in res6["im_travel"]["reason"],
                  res6["im_travel"]["reason"])
            check("탭6 IM스타트 가입조건 미충족", not res6["im_start"]["valid"], res6["im_start"]["reason"])
            check("탭6 가입조건 YES 뱃지", page.locator("#moTable .mo-yes").count() >= 30,
                  page.locator("#moTable .mo-yes").count())
            page.screenshot(path=os.path.join(SHOT, "23-tab6-적립형.png"), full_page=True)

            # --- 성별·납입년수·개시나이 전환 ---
            page.click('#moGender [data-gender="여자"]')
            page.wait_for_timeout(400)
            fem = {r["id"]: r for r in page.evaluate("window.__monthlyTab.results()")}
            check("탭6 여자 지급률 반영(IBK 감소)", fem["ibk"]["monthlyPay"] < res6["ibk"]["monthlyPay"],
                  (fem["ibk"]["monthlyPay"], res6["ibk"]["monthlyPay"]))
            page.click('#moGender [data-gender="남자"]')
            page.click('#moQuickPay [data-pay="20"]')
            page.wait_for_timeout(400)
            sm20 = txt(page, "#moSummary").replace("\n", " ")
            check("탭6 20년납 — 총 납입 240,000,000원 · 거치 0년", "240,000,000원" in sm20 and "거치년수 0년" in sm20, sm20)
            page.click('#moQuickStart [data-start="70"]')
            page.wait_for_timeout(400)
            sm70 = txt(page, "#moSummary").replace("\n", " ")
            check("탭6 70세 개시 — 남은년수 25년 · 거치 5년",
                  "25년" in sm70 and "거치년수 5년" in sm70, sm70)
            page.click('#moQuickPay [data-pay="10"]')
            page.click('#moQuickStart [data-start="65"]')
            page.wait_for_timeout(400)

            # --- KDB 연금선지급 ---
            check("탭6 선지급률 버튼 4개", page.locator("#moAdvRate .seg-btn").count() == 4)
            check("탭6 선지급 기본 20%", page.evaluate("window.__monthlyTab.state()")["advRate"] == 20)
            adv20 = txt(page, "#moAdvTable")
            check("탭6 선지급 20% — 일시금 49,270,000원", "49,270,000원" in adv20, adv20[:200])
            page.click('#moAdvRate [data-adv="40"]')
            page.wait_for_timeout(450)
            adv40 = txt(page, "#moAdvTable")
            check("탭6 선지급 40% — 변액은 30% 상한", "최대 30% 선지급" in adv40, adv40[:200])
            check("탭6 선지급 40% — 변액 73,905,000원", "73,905,000원" in adv40, adv40[:240])
            check("탭6 선지급 40% — 비변액 98,540,000원", "98,540,000원" in adv40, adv40[:240])
            check("탭6 선지급 분할표 2블록", page.locator(".mo-split-block").count() == 2)
            check("탭6 선지급 10년·5년 분할 문구", "10년 분할" in txt(page, "#moAdvSplit") and "5년 분할" in txt(page, "#moAdvSplit"))
            page.click('#moAdvRate [data-adv="20"]')
            page.wait_for_timeout(300)

            # --- 비교안내장 ---
            check("탭6 안내장 보험사 체크 9개", page.locator("#moChecks input").count() == 9)
            check("탭6 안내장 기본 선택 3사", page.locator("#moChecks input:checked").count() == 3)
            check("탭6 안내장 표 16행", page.locator("#moSheetTable tbody tr").count() == 16,
                  page.locator("#moSheetTable tbody tr").count())
            sheet_txt = txt(page, "#moSheetBody")
            check("탭6 안내장 제목", "국내 매월 적립형 연금 비교 제안서" in sheet_txt, sheet_txt[:80])
            check("탭6 안내장 상담문의 카카오채널", "든든한 금융파트너스" in sheet_txt and "pf.kakao.com/_QZdWX" in sheet_txt)
            check("탭6 안내장 예금자보호 안내", "예금자보호법" in sheet_txt)
            check("탭6 안내장 사망보험금 기준", "사망보험금 기준" in sheet_txt)
            page.uncheck('#moChecks input[value="ibk"]')
            page.wait_for_timeout(400)
            check("탭6 안내장 보험사 해제 시 열 감소", page.locator("#moSheetTable thead th").count() == 3,
                  page.locator("#moSheetTable thead th").count())
            page.check('#moChecks input[value="ibk"]')
            page.wait_for_timeout(300)

            # --- 보험사 요율표 설정 ---
            page.click("#moRatesCard > summary")
            page.wait_for_timeout(400)
            check("탭6 요율표 9개 카드", page.locator(".mo-rate-card").count() == 9)
            check("탭6 요율 입력 441개", page.locator(".mo-raw").count() == 441, page.locator(".mo-raw").count())
            r1_ibk = page.locator('.mo-raw[data-ci="1"][data-field="r1"]')
            check("탭6 요율 IBK 제1금리 8.0", r1_ibk.input_value() == "8")
            r1_ibk.fill("8.5")
            r1_ibk.dispatch_event("change")
            page.wait_for_timeout(450)
            edit = {r["id"]: r for r in page.evaluate("window.__monthlyTab.results()")}
            check("탭6 요율 수정 즉시 재계산", edit["ibk"]["pensionBase"] == 273425000, edit["ibk"]["pensionBase"])
            check("탭6 요율 수정 — 저장 전 표시", page.locator("#moRatesDirty").is_visible())
            page.click('.mo-rate-card[data-ci="1"] [data-reset]')
            page.wait_for_timeout(450)
            back = {r["id"]: r for r in page.evaluate("window.__monthlyTab.results()")}
            check("탭6 회사별 초기화 복원", back["ibk"]["pensionBase"] == 264400000, back["ibk"]["pensionBase"])

            # --- 탭 ① 비교표에 담기 ---
            page.click('.mo-top-card[data-id="ibk"] [data-add="ibk"]')
            page.wait_for_timeout(500)
            added = [p for p in page.evaluate("window.__pensionApp.getState().plans") if p["sourceKey"] == "monthly:ibk"]
            check("탭6 IBK를 탭 ①에 담기", len(added) == 1 and "IBK" in added[0]["name"], added[:1])
            check("탭6 담은 상품 월 수령액", bool(added) and round(added[0]["payoutMonthly"]) == 1371627, added[:1])

            # --- 저장/복원 ---
            page.click('#moQuickStart [data-start="70"]')
            page.click('#moGender [data-gender="여자"]')
            page.wait_for_timeout(400)
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(600)
            page.click('#tabbar .tab[data-tab="monthly"]')
            page.wait_for_timeout(500)
            st6 = page.evaluate("window.__monthlyTab.state()")
            check("탭6 조건 복원(개시나이·성별·월납·납기)",
                  st6["startAge"] == 70 and st6["gender"] == "여자" and st6["monthly"] == 1000000 and st6["payYears"] == 10, st6)
            page.click('#moQuickStart [data-start="65"]')
            page.click('#moGender [data-gender="남자"]')
            page.wait_for_timeout(400)

            # --- 탭 6에서 인쇄 → 비교안내장만 A4 ---
            page.emulate_media(media="print")
            page.wait_for_timeout(400)
            check("탭6 인쇄 — 탭1 리포트 숨김", not page.locator("#tab-compare").is_visible())
            check("탭6 인쇄 — 탭6 표시", page.locator("#tab-monthly").is_visible())
            check("탭6 인쇄 — 입력·상세표 숨김", not page.locator("#tab-monthly .mo-inputs").is_visible() and
                  not page.locator("#moTable").is_visible())
            check("탭6 인쇄 — 안내장 표시", page.locator("#moSheetBody").is_visible())
            pdf6 = os.path.join(SHOT, "tab6-report.pdf")
            page.pdf(path=pdf6, format="A4", print_background=True,
                     margin={"top": "9mm", "bottom": "9mm", "left": "10mm", "right": "10mm"})
            page.emulate_media(media="screen")
            try:
                import fitz
                d6 = fitz.open(pdf6)
                check("탭6 PDF 1장", d6.page_count == 1, d6.page_count)
                t6 = d6[0].get_text().replace("\n", "").replace(" ", "")
                check("탭6 PDF 제목", "국내매월적립형연금비교제안서" in t6, t6[:120])
                check("탭6 PDF 금액", "1,371,627원" in t6)
                d6[0].get_pixmap(dpi=105).save(os.path.join(SHOT, "24-tab6-인쇄.png"))
            except Exception as e:  # noqa: BLE001
                check("탭6 PDF 확인", False, e)
            page.click('#tabbar .tab[data-tab="lumpsum"]')
            page.wait_for_timeout(400)

            # ============ 9. A4 리포트 (탭 5에서 인쇄해도 탭 1 리포트) ============
            page.emulate_media(media="print")
            page.wait_for_timeout(400)
            check("인쇄 시 탭바 숨김", not page.locator("#tabbar").is_visible())
            check("인쇄 시 탭1 리포트 표시", page.locator("#tab-compare").is_visible())
            check("인쇄 시 탭5 숨김", not page.locator("#tab-lumpsum").is_visible())
            check("인쇄 시 탭4 숨김", not page.locator("#tab-preset").is_visible())
            check("인쇄 리포트 하단 카카오채널", page.locator("#printKakao").is_visible())
            check("인쇄 시 탭2 숨김", not page.locator("#tab-intl").is_visible())
            page.screenshot(path=os.path.join(SHOT, "09-print-preview.png"), full_page=True)
            pdf_path = os.path.join(SHOT, "report.pdf")
            page.pdf(path=pdf_path, format="A4", print_background=True,
                     margin={"top": "9mm", "bottom": "9mm", "left": "10mm", "right": "10mm"})
            page.emulate_media(media="screen")
            try:
                import fitz
                doc = fitz.open(pdf_path)
                check("PDF A4 1장", doc.page_count == 1, doc.page_count)
                pg = doc[0]
                pix = pg.get_pixmap(dpi=110)
                pix.save(os.path.join(SHOT, "10-print-page.png"))
                t = pg.get_text().replace("\n", "").replace(" ", "")
                check("PDF에 담은 4개 상품", all(k in t for k in ("해외달러유배당", "단기납종신", "Generali", "ITA")), t[:160])
                check("PDF에 유의사항 고지문", "본화면의수치는" in t)
                check("PDF 하단 카카오채널 링크", "pf.kakao.com/_QZdWX" in t or "든든한금융파트너스카카오채널" in t)
            except Exception as e:  # noqa: BLE001
                check("PDF 페이지 확인", False, e)
            page.emulate_media(media="screen")

            # ============ 10. 모바일 390 (3탭 모두) ============
            m = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True,
                                    has_touch=True, device_scale_factor=2, locale="ko-KR")
            mp = m.new_page()
            mp.on("pageerror", lambda e: errors.append("mobile pageerror: " + str(e)))
            mp.goto(BASE, wait_until="networkidle")
            mp.wait_for_timeout(500)
            check("모바일 탭1 가로 스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
                  mp.evaluate("document.documentElement.scrollWidth"))
            check("모바일 탭1 바로담기 버튼 표시", mp.locator("#quickAdd").is_visible() and
                  mp.locator("#quickAdd .qa-btn").count() >= 15, mp.locator("#quickAdd .qa-btn").count())
            mp.screenshot(path=os.path.join(SHOT, "11-mobile-tab1.png"), full_page=True)
            mp.click('#tabbar .tab[data-tab="intl"]')
            mp.wait_for_timeout(500)
            check("모바일 탭2 가로 스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
                  mp.evaluate("document.documentElement.scrollWidth"))
            check("모바일 탭2 카드 4개", mp.locator("#intlGrid .intl-card").count() == 4)
            mp.screenshot(path=os.path.join(SHOT, "12-mobile-tab2.png"), full_page=True)
            mp.click('#tabbar .tab[data-tab="ita"]')
            mp.wait_for_timeout(500)
            check("모바일 탭3 가로 스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
                  mp.evaluate("document.documentElement.scrollWidth"))
            check("모바일 탭3 담기 버튼", mp.locator("#itaAdd").is_visible())
            mp.screenshot(path=os.path.join(SHOT, "13-mobile-tab3.png"), full_page=True)
            mp.click('#tabbar .tab[data-tab="preset"]')
            mp.wait_for_timeout(500)
            check("모바일 탭4 가로 스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
                  mp.evaluate("document.documentElement.scrollWidth"))
            check(f"모바일 탭4 실측 행 {P_OK}건", mp.locator("#presetTableWrap tbody tr").count() == P_OK)
            check("모바일 플로팅 카카오", mp.locator("#kakaoFloat").is_visible())
            shot(mp, os.path.join(SHOT, "17-mobile-tab4.png"))
            mp.click('#tabbar .tab[data-tab="lumpsum"]')
            mp.wait_for_timeout(600)
            check("모바일 탭5 가로 스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
                  mp.evaluate("document.documentElement.scrollWidth"))
            check("모바일 탭5 대면 카드 4개", mp.locator(".ls-card").count() == 4,
                  mp.locator(".ls-card").count())
            check("모바일 탭5 요약 계산(대면 기본)", "395,095원" in mp.locator("#lsSummary").inner_text(),
                  mp.locator("#lsSummary").inner_text()[:140])
            check("모바일 탭5 판매채널 버튼 5개", mp.locator("#lsChannel .seg-btn").count() == 5)
            check("모바일 탭5 카드 1열", mp.evaluate("getComputedStyle(document.querySelector('#lsCards')).gridTemplateColumns.split(' ').length") == 1)
            mp.click('#tabbar .tab[data-tab="monthly"]')
            mp.wait_for_timeout(700)
            check("모바일 탭6 가로 스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
                  mp.evaluate("document.documentElement.scrollWidth"))
            check("모바일 탭6 요약 2열", mp.evaluate("getComputedStyle(document.querySelector('#moSummary')).gridTemplateColumns.split(' ').length") == 2)
            check("모바일 탭6 TOP 카드 1열", mp.evaluate("getComputedStyle(document.querySelector('#moTop3')).gridTemplateColumns.split(' ').length") == 1)
            check("모바일 탭6 계산", "120,000,000원" in mp.locator("#moSummary").inner_text(),
                  mp.locator("#moSummary").inner_text()[:120])
            mp.screenshot(path=os.path.join(SHOT, "25-mobile-tab6.png"), full_page=True)
            mp.screenshot(path=os.path.join(SHOT, "20-mobile-tab5.png"), full_page=True)
            m.close()

            # ============ 11. 태블릿 ============
            t = browser.new_context(viewport={"width": 834, "height": 1112}, locale="ko-KR")
            tp = t.new_page()
            tp.goto(BASE, wait_until="networkidle")
            tp.wait_for_timeout(400)
            tp.click('#tabbar .tab[data-tab="intl"]')
            tp.wait_for_timeout(400)
            tp.screenshot(path=os.path.join(SHOT, "14-tablet-tab2.png"), full_page=True)
            check("태블릿 탭2 2열 배치", tp.locator("#intlGrid .intl-card").count() == 4
                  and tp.evaluate("getComputedStyle(document.querySelector('#intlGrid')).gridTemplateColumns.split(' ').length") == 2)
            t.close()

            # ============ 12. 백데이터 배지 · 상담정보 전 탭 연동 · ITA 강조 ============
            # 저장된 값이 없는 새 브라우저로 확인한다(기본값이 바뀌지 않았는지 함께 본다).
            lc = browser.new_context(viewport={"width": 1440, "height": 950}, locale="ko-KR")
            lp = lc.new_page()
            lp.on("console", lambda m: errors.append("console:" + m.type + ": " + m.text) if m.type == "error" else None)
            lp.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
            lp.on("dialog", lambda d: d.accept())
            lp.goto(BASE, wait_until="networkidle")
            lp.wait_for_timeout(700)

            check("백데이터 배지 표시", lp.locator("#syncBar").is_visible())
            last_checked = lp.evaluate("() => (window.APP_SYNC_STATUS || {}).lastChecked || ''")
            check("백데이터 확인일만 작게 표기", bool(last_checked) and ("백데이터 확인 " + last_checked) in txt(lp, "#syncBar"), txt(lp, "#syncBar"))
            check("기본 상태는 경고 아님", "is-alert" not in (lp.get_attribute("#syncBar", "class") or ""))
            lp.evaluate("""() => { window.APP_SYNC_STATUS = { lastChecked:'2026-12-07', needsUpdate:true, updatedAt:'2026-12-07',
                summary:'탭 ⑥ 확정금리 2건 변경', tabs:[{tab:'monthly',label:'탭 ⑥ 매월 적립형',summary:'요율표 2건'}] };
                window.__pensionApp.renderSyncStatus(); }""")
            bar_txt = txt(lp, "#syncBar")
            check("업데이트 필요 배지", "is-alert" in (lp.get_attribute("#syncBar", "class") or ""))
            check("업데이트 필요 문구", "원본 백데이터 업데이트 필요함" in bar_txt, bar_txt)
            check("업데이트 요약·탭 설명", "확정금리 2건" in bar_txt and "탭 ⑥" in bar_txt, bar_txt)
            check("업데이트 툴팁", "2026-12-07" in (lp.get_attribute("#syncBar", "title") or ""))
            lp.evaluate("""() => { window.APP_SYNC_STATUS = { lastChecked:'2026-11-30', needsUpdate:false, updatedAt:'', summary:'' };
                window.__pensionApp.renderSyncStatus(); }""")

            # 상담정보 → 전 탭
            lp.fill("#custName", "김테스트")
            lp.dispatch_event("#custName", "input")
            lp.fill("#custBirth", "801216")
            lp.dispatch_event("#custBirth", "change")
            lp.wait_for_timeout(250)
            check("생년월일 801216 → 1980-12-16", lp.input_value("#custBirth") == "1980-12-16", lp.input_value("#custBirth"))
            check("생년월일 → 나이 자동(45세)", lp.input_value("#custAge") == "45", lp.input_value("#custAge"))
            lp.fill("#custRetire", "65")
            lp.dispatch_event("#custRetire", "input")
            lp.wait_for_timeout(450)

            lp.click('#tabbar .tab[data-tab="monthly"]')
            lp.wait_for_timeout(650)
            check("탭6 고객명 연동", lp.input_value("#moName") == "김테스트", lp.input_value("#moName"))
            check("탭6 생년월일 연동", lp.input_value("#moDob") == "1980-12-16", lp.input_value("#moDob"))
            check("탭6 개시나이 연동", lp.input_value("#moStart") == "65", lp.input_value("#moStart"))
            check("탭6 보험나이 46세", "46세" in txt(lp, "#moSummary").replace("\n", " "), txt(lp, "#moSummary")[:80])
            check("탭6 안내장 고객명·생년월일", "김테스트" in txt(lp, "#moSheetName") and "1980-12-16" in txt(lp, "#moSheetDob"))
            check("탭6 연동 안내(생년월일 있음)", "연동 중" in txt(lp, "#moLinkNote"), txt(lp, "#moLinkNote"))
            lp.evaluate("window.__pensionApp.updateCustomer({birth:''}, 'compare')")
            lp.wait_for_timeout(300)
            check("탭6 나이만 있으면 생년월일 요청", "생년월일이 있어야" in txt(lp, "#moLinkNote"), txt(lp, "#moLinkNote"))
            lp.evaluate("window.__pensionApp.updateCustomer({birth:'1980-12-16', age:45}, 'compare')")
            lp.wait_for_timeout(300)

            lp.click('#tabbar .tab[data-tab="lumpsum"]')
            lp.wait_for_timeout(500)
            ls_st = lp.evaluate("window.__lumpsumTab.state()")
            check("탭5 가입나이 연동(45)", ls_st["joinAge"] == 45, ls_st["joinAge"])
            check("탭5 개시 시점 연동(만 55세 10년차)", ls_st["start"] == "s10", ls_st["start"])

            lp.click('#tabbar .tab[data-tab="preset"]')
            lp.wait_for_timeout(600)
            check("탭4 가입나이 연동(45→실측 50)", lp.input_value("#presetJoin") == "50", lp.input_value("#presetJoin"))
            check("탭4 개시나이 연동(65)", lp.input_value("#presetStart") == "65", lp.input_value("#presetStart"))
            check("탭4 연동 안내 문구", lp.locator("#presetLinkNote").is_visible() and "45세" in txt(lp, "#presetLinkNote"),
                  txt(lp, "#presetLinkNote"))

            # 개별 탭 → 탭1
            lp.click('#tabbar .tab[data-tab="lumpsum"]')
            lp.wait_for_timeout(400)
            lp.fill("#lsJoinAge", "52")
            lp.dispatch_event("#lsJoinAge", "input")
            lp.wait_for_timeout(500)
            check("탭5 → 탭1 나이", lp.evaluate("window.__pensionApp.customer().age") == 52,
                  lp.evaluate("window.__pensionApp.customer()"))
            check("탭5 → 탭1 나이·생년월일 일치", lp.evaluate("window.__pensionApp.customer().birth") == "1973-12-16",
                  lp.evaluate("window.__pensionApp.customer()"))
            lp.click('#lsStart [data-start="s55"]')
            lp.wait_for_timeout(500)
            check("탭5 → 탭1 목표 은퇴(만 55세)", lp.evaluate("window.__pensionApp.customer().retireAge") == 55,
                  lp.evaluate("window.__pensionApp.customer()"))

            lp.click('#tabbar .tab[data-tab="monthly"]')
            lp.wait_for_timeout(600)
            lp.fill("#moDob", "1975-05-05")
            lp.dispatch_event("#moDob", "change")
            lp.wait_for_timeout(600)
            cust = lp.evaluate("window.__pensionApp.customer()")
            check("탭6 → 탭1 생년월일", cust["birth"] == "1975-05-05", cust)
            check("탭6 → 탭1 나이(만 51)", cust["age"] == 51, cust)
            lp.click('#moQuickStart [data-start="70"]')
            lp.wait_for_timeout(600)
            check("탭6 → 탭1 목표 은퇴 70", lp.evaluate("window.__pensionApp.customer().retireAge") == 70,
                  lp.evaluate("window.__pensionApp.customer()"))

            # 나이 수정 → 생년월일 연도 보정
            lp.click('#tabbar .tab[data-tab="compare"]')
            lp.wait_for_timeout(300)
            lp.fill("#custAge", "60")
            lp.dispatch_event("#custAge", "input")
            lp.wait_for_timeout(400)
            check("나이 수정 시 생년월일 연도 보정", lp.input_value("#custBirth") == "1966-05-05", lp.input_value("#custBirth"))

            # 환율 연동 (탭 ②·③)
            lp.fill("#fxRate", "1500")
            lp.dispatch_event("#fxRate", "input")
            lp.wait_for_timeout(500)
            lp.click('#tabbar .tab[data-tab="intl"]')
            lp.wait_for_timeout(500)
            check("탭2 수동 환율 1,500", "1,500" in txt(lp, "#intlRateLabel"), txt(lp, "#intlRateLabel"))
            check("탭2 직접입력칸 1,500", lp.input_value("#intlRateManual") == "1,500", lp.input_value("#intlRateManual"))
            lp.click('#tabbar .tab[data-tab="ita"]')
            lp.wait_for_timeout(500)
            check("탭3 환율 1,500", "1,500" in txt(lp, "#itaRateLabel"), txt(lp, "#itaRateLabel"))
            lp.click('#tabbar .tab[data-tab="intl"]')
            lp.wait_for_timeout(400)
            lp.fill("#intlRateManual", "1,300")
            lp.dispatch_event("#intlRateManual", "input")
            lp.dispatch_event("#intlRateManual", "change")
            lp.wait_for_timeout(600)
            check("탭2 → 탭1 환율", lp.evaluate("window.__pensionApp.customer().fxRate") == 1300,
                  lp.evaluate("window.__pensionApp.customer()"))
            lp.click('#tabbar .tab[data-tab="compare"]')
            lp.wait_for_timeout(300)
            check("탭1 환율칸 1300", lp.input_value("#fxRate") == "1300", lp.input_value("#fxRate"))

            # ITA 강조 — 수익률 해제, 만기환급금(USD·원화) 2개 강조
            lp.click('#tabbar .tab[data-tab="ita"]')
            lp.wait_for_timeout(500)
            check("ITA 강조 카드 2개", lp.locator("#itaSummary .ita-scard.hl").count() == 2,
                  lp.locator("#itaSummary .ita-scard.hl").count())
            hl_labels = lp.locator("#itaSummary .ita-scard.hl .lbl").all_inner_texts()
            check("ITA 강조 = 만기환급금 USD·원화",
                  hl_labels == ["예상 만기환급금 (USD)", "예상 만기환급금 (원화)"], hl_labels)
            check("ITA 수익률 카드 강조 해제", "hl" not in (lp.locator("#itaSummary .ita-scard").nth(1).get_attribute("class") or ""))
            check("ITA 강조 글자 확대",
                  lp.evaluate("getComputedStyle(document.querySelector('#itaSummary .ita-scard.hl .val')).fontSize") == "20px")
            lp.screenshot(path=os.path.join(SHOT, "26-전탭연동-ITA강조.png"), full_page=True)

            # 저장 유지
            lp.reload(wait_until="networkidle")
            lp.wait_for_timeout(900)
            cust = lp.evaluate("window.__pensionApp.customer()")
            check("새로고침 후 상담정보 유지", cust["name"] == "김테스트" and cust["birth"] == "1966-05-05" and cust["age"] == 60, cust)
            check("새로고침 후 탭6 연동 유지", lp.evaluate("window.__monthlyTab.state().name") == "김테스트",
                  lp.evaluate("window.__monthlyTab.state()"))
            check("인쇄 머리말 상담정보", "김테스트" in txt(lp, "#printMeta"), txt(lp, "#printMeta"))
            lc.close()

            # ============ 12b. 탭 ① [다른 탭 상품 바로 담기] ============
            # 저장된 값이 없는 새 브라우저에서 기본 4개 상품 기준으로 확인한다.
            qc = browser.new_context(viewport={"width": 1440, "height": 1100}, locale="ko-KR")
            qp = qc.new_page()
            qp.on("console", lambda m: errors.append("console:" + m.type + ": " + m.text) if m.type == "error" else None)
            qp.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
            qp.on("dialog", lambda d: d.accept())
            qp.goto(BASE, wait_until="networkidle")
            qp.wait_for_timeout(800)

            check("탭1 바로담기 영역 표시", qp.locator("#quickAdd").is_visible())
            check("바로담기 5개 탭 묶음", qp.locator("#quickAdd .qa-row").count() == 5,
                  qp.locator("#quickAdd .qa-row").count())
            rows_src = [s.strip() for s in qp.locator("#quickAdd .qa-row .qa-src").all_inner_texts()]
            check("바로담기 탭 이름 순서",
                  rows_src == ["탭 ② 해외 유배당", "탭 ③ 글로벌 자산", "탭 ④ 국내 3사", "탭 ⑤ 일시납", "탭 ⑥ 매월 적립형"], rows_src)
            check("탭② 바로담기 4사", qp.locator('#quickAdd .qa-btn[data-src="intl"]').count() == 4)
            check("탭③ 바로담기 1개(ITA)", qp.locator('#quickAdd .qa-btn[data-src="ita"]').count() == 1)
            check("탭④ 바로담기 3사", qp.locator('#quickAdd .qa-btn[data-src="preset"]').count() == 3)
            check("탭⑤ 바로담기 대면 카드 4개", qp.locator('#quickAdd .qa-btn[data-src="lumpsum"]').count() == 4)
            check("탭⑥ 바로담기 9종", qp.locator('#quickAdd .qa-btn[data-src="monthly"]').count() == 9)
            qa_txt = qp.locator("#quickAdd").inner_text()
            check("바로담기 3사 라벨에 설계 조건", "만40·30만·10년납·65세" in qa_txt, qa_txt[:200])
            qp.screenshot(path=os.path.join(SHOT, "27-탭1-바로담기.png"), full_page=True)

            # 4개가 선택된 상태에서 누르면 가득 참 안내 + 상품은 담아 두되(B) 상단 칩 줄에는 중복해 두지 않는다
            qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.click()
            qp.wait_for_timeout(450)
            check("4개 가득 상태 안내", "가득 찼습니다" in txt(qp, "#toast"), txt(qp, "#toast"))
            check("상단 칩 줄은 기본 4개만(중복 없음)", qp.locator("#planChips .chip").count() == 4,
                  qp.locator("#planChips .chip").count())
            check("담아 둔 버튼은 is-added",
                  "is-added" in (qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.get_attribute("class") or ""),
                  qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.get_attribute("class"))
            check("배지는 그대로 4", txt(qp, "#tabCountBadge") == "4")

            # 자리를 비우고 탭 ②·④·⑤·⑥ 버튼으로 각각 담기
            for _ in range(4):
                qp.locator("#planChips .chip input:checked").first.click()
                qp.wait_for_timeout(140)
            check("선택 0개로 비움", qp.locator("#planChips .chip input:checked").count() == 0)
            qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.click()
            qp.wait_for_timeout(400)
            qp.locator('#quickAdd .qa-btn[data-src="preset"]').first.click()
            qp.wait_for_timeout(400)
            qp.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.click()
            qp.wait_for_timeout(400)
            qp.locator('#quickAdd .qa-btn[data-src="monthly"]').first.click()
            qp.wait_for_timeout(450)
            check("바로담기 4개 담김", txt(qp, "#tabCountBadge") == "4", txt(qp, "#tabCountBadge"))
            check("담은 버튼 is-on 표시",
                  "is-on" in (qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.get_attribute("class") or "") and
                  "is-on" in (qp.locator('#quickAdd .qa-btn[data-src="preset"]').first.get_attribute("class") or ""))
            heads_qa = [h.replace("\n", " ") for h in qp.locator("#cmpTable thead .plan-head").all_inner_texts()]
            check("비교표 머리글에 4탭 상품",
                  any("Generali" in h for h in heads_qa) and any("IBK연금보험" in h for h in heads_qa)
                  and any("동양생명" in h for h in heads_qa) and any("KDB 더!행복드림변액" in h for h in heads_qa), heads_qa)

            plans_qa = qp.evaluate("window.__pensionApp.getState().plans")
            by_src = {p["sourceKey"]: p for p in plans_qa}
            ibk_src = [k for k in by_src if k.startswith("preset:ibk:")]
            check("국내 3사 IBK 설계 담김", len(ibk_src) == 1, list(by_src))
            if ibk_src:
                ibk_plan = by_src[ibk_src[0]]
                ibk_row = [r for r in PROWS if r["company"] == "ibk" and r["status"] == "ok"
                           and r["joinMan"] == 40 and r["start"] == 65 and r["term"] == 10 and r["premium"] == 300000][0]
                check("IBK 플랜 총납입 = 30만×120", ibk_plan["monthly"] * 12 * ibk_plan["payYears"] == 36000000, ibk_plan)
                check("IBK 플랜 월 수령액 = 계산기 실측",
                      round(ibk_plan["payoutMonthly"]) == ibk_row["monthlyStd"],
                      (ibk_plan["payoutMonthly"], ibk_row["monthlyStd"]))
                check("IBK 개시시점 환급률 = 적립액/납입",
                      abs(ibk_plan["rates"]["start"] - ibk_row["refundAtStart"] / 36000000 * 100) < 0.001,
                      ibk_plan["rates"])

            ls_src = [k for k in by_src if k.startswith("lumpsum:")]
            check("일시납 대표 담김", len(ls_src) == 1, list(by_src))
            if ls_src:
                ls_plan = by_src[ls_src[0]]
                check("일시납 총납입 = 원금 1억", round(ls_plan["monthly"] * 12 * ls_plan["payYears"]) == 100000000, ls_plan["monthly"])
                ls_prod = [p for p in LS_PRODUCTS if p["id"] == "ls45"][0]
                check("일시납 5년 적립률 = 공시값", abs(ls_plan["rates"]["y5"] - ls_prod["rate5"]) < 0.001, ls_plan["rates"])
                check("일시납 개시 51세 · 종신", ls_plan["startAge"] == 51 and "종신" in ls_plan["payoutType"],
                      (ls_plan["startAge"], ls_plan["payoutType"]))

            mo_res = {r["id"]: r for r in qp.evaluate("window.__monthlyTab.results()")}
            mo_src = [k for k in by_src if k.startswith("monthly:")]
            check("매월 적립형 담김", len(mo_src) == 1, list(by_src))
            if mo_src:
                mo_plan = by_src[mo_src[0]]
                mo_id = mo_src[0].split(":", 1)[1]
                check("매월 적립형 월 수령액 = 탭6 계산",
                      round(mo_plan["payoutMonthly"]) == round(mo_res[mo_id]["monthlyPay"]), mo_plan["payoutMonthly"])
                check("매월 적립형 개시 환급률 = 적립률",
                      abs(mo_plan["rates"]["start"] - mo_res[mo_id]["accumRate"]) < 0.01, mo_plan["rates"])

            # 실측값이 없는 시점은 0원이 아니라 '—'로 표시
            row5 = qp.locator("#cmpTable tbody tr").nth(5).inner_text()
            check("미조회 시점은 —로 표시(0원 아님)", "0원" not in row5 and "—" in row5, row5[:160])
            qp.screenshot(path=os.path.join(SHOT, "28-탭1-4탭상품-비교표.png"), full_page=True)

            # 같은 버튼을 다시 누르면 비교표에서 바로 빠진다(토글) → 한 번 더 누르면 다시 담긴다
            before_n = len(qp.evaluate("window.__pensionApp.getState().plans"))
            qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.click()
            qp.wait_for_timeout(450)
            after_n = len(qp.evaluate("window.__pensionApp.getState().plans"))
            check("✓ 버튼 재클릭 = 비교표에서 해제(중복 없음)",
                  before_n == after_n and "뺐습니다" in txt(qp, "#toast"),
                  (before_n, after_n, txt(qp, "#toast")))
            check("해제 후 배지 1 감소", txt(qp, "#tabCountBadge") == "3", txt(qp, "#tabCountBadge"))
            check("해제된 버튼은 ✓ → is-added",
                  "is-added" in (qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.get_attribute("class") or ""),
                  qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.get_attribute("class"))
            heads_off = [h.replace("\n", " ") for h in qp.locator("#cmpTable thead .plan-head").all_inner_texts()]
            check("해제한 상품은 비교표에서 사라짐", all("Generali" not in h for h in heads_off), heads_off)
            qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.click()
            qp.wait_for_timeout(450)
            check("다시 누르면 재담김(4/4)", txt(qp, "#tabCountBadge") == "4",
                  txt(qp, "#tabCountBadge"))
            check("재담김 토스트", "담았습니다" in txt(qp, "#toast"), txt(qp, "#toast"))

            # 탭 ② 납입기간을 5년납으로 → 버튼 라벨·담긴 조건이 따라온다
            qp.click('#tabbar .tab[data-tab="intl"]')
            qp.wait_for_timeout(350)
            qp.click('#intlTerm [data-term="5"]')
            qp.wait_for_timeout(400)
            qp.click('#tabbar .tab[data-tab="compare"]')
            qp.wait_for_timeout(400)
            intl_btns = [b.replace("\n", " ") for b in qp.locator('#quickAdd .qa-btn[data-src="intl"]').all_inner_texts()]
            check("5년납이면 탭② 버튼 4종(판매중 4종)", len(intl_btns) == 4, intl_btns)
            check("5년납 라벨 반영", all("5년납" in b for b in intl_btns), intl_btns)
            qp.locator('#quickAdd .qa-btn[data-src="intl"]').first.click()
            qp.wait_for_timeout(450)
            plans_qa2 = qp.evaluate("window.__pensionApp.getState().plans")
            gen = [p for p in plans_qa2 if p["sourceKey"].startswith("intl:generali")]
            check("탭② 5년납 담기 = 5년납 1개만(2년납 별도 유지)",
                  len(gen) == 2 and any(p["payYears"] == 5 for p in gen) and any(p["payYears"] == 2 for p in gen),
                  [p["sourceKey"] for p in plans_qa2])

            # 상담정보 나이를 바꾸면 탭 ④ 버튼의 설계가 따라온다
            qp.fill("#custAge", "47")
            qp.dispatch_event("#custAge", "input")
            qp.wait_for_timeout(500)
            preset_btns = [b.replace("\n", " ") for b in qp.locator('#quickAdd .qa-btn[data-src="preset"]').all_inner_texts()]
            check("나이 47 → 탭④ 버튼이 만50 실측으로 변경", all("만50" in b for b in preset_btns), preset_btns)

            # 상단 「모두 해제」 — 비교표를 비우고 담는 자리로 안내
            qp.click("#btnClearPlans")
            qp.wait_for_timeout(450)
            check("모두 해제 → 배지 0", txt(qp, "#tabCountBadge") == "0", txt(qp, "#tabCountBadge"))
            check("모두 해제 → 선택 0개", qp.locator("#planChips .chip input:checked").count() == 0)
            check("모두 해제 → 안내 문구로", "담아 주세요" in txt(qp, "#cmpTable"), txt(qp, "#cmpTable")[:120])
            check("모두 해제 → ✓ 버튼 없음", qp.locator("#quickAdd .qa-btn.is-on").count() == 0,
                  qp.locator("#quickAdd .qa-btn.is-on").count())
            check("모두 해제 → 차트 범례도 비움", qp.locator("#legend .legend-item").count() == 0,
                  qp.locator("#legend .legend-item").count())
            qp.screenshot(path=os.path.join(SHOT, "29-탭1-모두해제.png"), full_page=True)
            qc.close()

            page.click('#tabbar .tab[data-tab="compare"]')
            page.wait_for_timeout(400)
            page.screenshot(path=os.path.join(SHOT, "15-desktop-final.png"), full_page=True)

            check("콘솔/페이지 에러 없음", not errors, errors[:5])
            browser.close()
    finally:
        srv.terminate()

    fails = [r for r in results if not r[1]]
    print("\n=== %d checks, %d failed ===" % (len(results), len(fails)))
    for f in fails:
        print("FAILED:", f[0], f[2])
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
