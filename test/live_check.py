from playwright.sync_api import sync_playwright
import json
import os

_local = json.load(open("/workspace/work/pension-comparison-app/data/presets.json", encoding="utf-8"))
EXPECT_OK = sum(1 for r in _local["rows"] if r["status"] == "ok")
EXPECT_IBK = sum(1 for r in _local["rows"] if r["status"] == "ok" and r["company"] == "ibk")
EXPECT_IM = sum(1 for r in _local["rows"] if r["status"] == "ok" and r["company"] == "im")
EXPECT_NA = sum(1 for r in _local["rows"] if r["status"] == "na")
_ls = json.loads(open("/workspace/work/pension-comparison-app/data/lumpsum-data.js", encoding="utf-8")
                 .read().split("window.LUMPSUM_DATA = ", 1)[1].rstrip().rstrip(";"))
LS_CH = _ls["meta"]["channelCounts"]
LS_MEM = [p for p in _ls["products"] if "대면" in p["channels"]]
LS_MEM_H = [p for p in LS_MEM if p["startYears"] is not None and 0 < p["startYears"] <= 5
            and not (p["company"].startswith("메트라이프") and p["startYears"] <= 3)]
LS_BANK = [p for p in _ls["products"] if "방카" in p["channels"]]
LS_BANK_H = [p for p in LS_BANK if p["startYears"] is not None and 0 < p["startYears"] <= 5
             and not (p["company"].startswith("메트라이프") and p["startYears"] <= 3)]
URL = "https://ruakun4566.github.io/pension-comparison-app/"
DOCS = "/workspace/work/pension-comparison-app/docs"
errs = []
res = []


def chk(n, ok, d=""):
    res.append((n, bool(ok), d))
    print(("PASS " if ok else "FAIL ") + n + (("  :: " + str(d)) if d and not ok else ""))


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 950}, locale="ko-KR")
    pg.on("console", lambda m: errs.append(m.type + ": " + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.goto(URL, wait_until="networkidle")
    pg.wait_for_timeout(900)
    chk("live 탭6개 한줄 노출", pg.locator("#tabbar .tab").count() == 6 and
        pg.evaluate("document.querySelector('#tabbar .tab[data-tab=\"monthly\"]').getBoundingClientRect().right <= window.innerWidth + 1"))
    chk("live 카카오 배지", pg.locator("#kakaoFloat").is_visible())
    chk("live 카카오 배지 링크", pg.locator("#kakaoFloat").get_attribute("href") == "https://pf.kakao.com/_QZdWX")
    pg.screenshot(path=os.path.join(DOCS, "live-tab1.png"), full_page=True)
    # 탭 ① 다른 탭 상품 바로 담기 (2026-12-01 추가)
    chk("live 탭① 바로담기 5탭 묶음", pg.locator("#quickAdd").is_visible() and pg.locator("#quickAdd .qa-row").count() == 5,
        pg.locator("#quickAdd .qa-row").count())
    chk("live 탭① 바로담기 버튼 21개", pg.locator("#quickAdd .qa-btn").count() == 21, pg.locator("#quickAdd .qa-btn").count())
    pg.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.click()
    pg.wait_for_timeout(450)
    chk("live 4개 가득 → 담아 둠(is-added)",
        "is-added" in (pg.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.get_attribute("class") or ""),
        pg.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.get_attribute("class"))
    chk("live 상단 칩 줄은 기본 4개만(중복 없음)", pg.locator("#planChips .chip").count() == 4,
        pg.locator("#planChips .chip").count())
    pg.click("#btnClearPlans")
    pg.wait_for_timeout(400)
    chk("live 모두 해제", pg.locator("#planChips .chip input:checked").count() == 0
        and pg.locator("#tabCountBadge").inner_text().strip() == "0", pg.locator("#tabCountBadge").inner_text())
    pg.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.click()
    pg.wait_for_timeout(450)
    chk("live 바로담기 클릭 시 담김(✓)",
        "is-on" in (pg.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.get_attribute("class") or "")
        and pg.locator("#tabCountBadge").inner_text().strip() == "1",
        pg.locator("#tabCountBadge").inner_text())
    pg.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.click()
    pg.wait_for_timeout(450)
    chk("live ✓ 재클릭 시 비교표에서 해제",
        "is-on" not in (pg.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.get_attribute("class") or "")
        and pg.locator("#tabCountBadge").inner_text().strip() == "0",
        (pg.locator("#tabCountBadge").inner_text(), pg.locator('#quickAdd .qa-btn[data-src="lumpsum"]').first.get_attribute("class")))
    pg.click('#tabbar .tab[data-tab="preset"]')
    pg.wait_for_timeout(700)
    chk(f"live 탭4 실측 행 {EXPECT_OK}", pg.locator("#presetTableWrap tbody tr").count() == EXPECT_OK, pg.locator("#presetTableWrap tbody tr").count())
    heads = pg.locator("#presetTableWrap thead th").all_inner_texts()
    chk("live 예상 연수령액 열", "예상 연 수령액" in heads)
    chk("live 카카오 카드 2링크", pg.locator(".kakao-card-actions a").count() == 2)
    pg.screenshot(path=os.path.join(DOCS, "tab4-preset-desktop.png"), full_page=True)
    pg.select_option("#presetCompany", "ibk")
    pg.wait_for_timeout(300)
    chk(f"live IBK {EXPECT_IBK}건", pg.locator("#presetTableWrap tbody tr").count() == EXPECT_IBK, pg.locator("#presetTableWrap tbody tr").count())
    pg.screenshot(path=os.path.join(DOCS, "tab4-preset-ibk.png"), full_page=True)
    pg.select_option("#presetCompany", "im")
    pg.wait_for_timeout(300)
    chk(f"live iM {EXPECT_IM}건", pg.locator("#presetTableWrap tbody tr").count() == EXPECT_IM, pg.locator("#presetTableWrap tbody tr").count())
    pg.screenshot(path=os.path.join(DOCS, "tab4-preset-im.png"), full_page=True)
    pg.select_option("#presetCompany", "all")
    pg.select_option("#presetStatus", "na")
    pg.wait_for_timeout(300)
    n = pg.locator("#presetTableWrap tbody tr").count()
    h2 = pg.locator("#presetTableWrap thead th").all_inner_texts()
    chk(f"live 불가 {EXPECT_NA}건", n == EXPECT_NA, n)
    chk("live 불가만 볼 때 수령액 열 숨김", "예상 연 수령액" not in h2, h2)
    pg.screenshot(path=os.path.join(DOCS, "tab4-preset-na.png"))  # 1,000행이 넘어 full_page 캡처 불가 → 뷰포트만
    pg.select_option("#presetStatus", "all")
    pg.wait_for_timeout(200)
    pg.emulate_media(media="print")
    pg.wait_for_timeout(400)
    chk("live 인쇄 카카오 하단", pg.locator("#printKakao").is_visible())
    chk("live 인쇄 탭4 숨김", not pg.locator("#tab-preset").is_visible())
    pdf = os.path.join(DOCS, "report-preset.pdf")
    pg.pdf(path=pdf, format="A4", print_background=True,
           margin={"top": "9mm", "bottom": "9mm", "left": "10mm", "right": "10mm"})
    pg.emulate_media(media="screen")
    import fitz
    d = fitz.open(pdf)
    chk("live PDF 1장", d.page_count == 1, d.page_count)
    t = d[0].get_text().replace("\n", "").replace(" ", "")
    chk("live PDF 카카오 문구", "pf.kakao.com/_QZdWX" in t)
    d[0].get_pixmap(dpi=105).save(os.path.join(DOCS, "report-preset-page.png"))
    m = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                      device_scale_factor=2, locale="ko-KR")
    mp = m.new_page()
    mp.on("pageerror", lambda e: errs.append("m: " + str(e)))
    mp.goto(URL, wait_until="networkidle")
    mp.wait_for_timeout(600)
    mp.click('#tabbar .tab[data-tab="preset"]')
    mp.wait_for_timeout(700)
    chk("live 모바일 가로스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
        mp.evaluate("document.documentElement.scrollWidth"))
    chk(f"live 모바일 탭4 실측 행 {EXPECT_OK}", mp.locator("#presetTableWrap tbody tr").count() == EXPECT_OK, mp.locator("#presetTableWrap tbody tr").count())
    mp.screenshot(path=os.path.join(DOCS, "tab4-preset-mobile.png"), full_page=True)
    pg.click('#tabbar .tab[data-tab="lumpsum"]')
    pg.wait_for_timeout(800)
    chk("live 탭5 판매채널 버튼 5개", pg.locator("#lsChannel .seg-btn").count() == 5,
        pg.locator("#lsChannel .seg-btn").all_inner_texts())
    chk(f"live 탭5 대면 {LS_CH['대면']}종 안내", f"{LS_CH['대면']}종" in pg.locator("#lsChannelNote").inner_text(),
        pg.locator("#lsChannelNote").inner_text()[:80])
    chk("live 탭5 기본 대면 카드 4개", pg.locator(".ls-card").count() == 4, pg.locator(".ls-card").count())
    sm = pg.locator("#lsSummary").inner_text()
    chk("live 탭5 1억 → 1억 2,745만 · 월 395,095원", "1억 2,745만원" in sm and "395,095원" in sm, sm)
    chk("live 탭5 방카 전용 KB 카드 없음(대면)", pg.locator('.ls-card[data-id="ls36"]').count() == 0)
    chk(f"live 탭5 대면 5년차 표 {len(LS_MEM_H)}+1행",
        pg.locator("#lsTableWrap tbody tr").count() == len(LS_MEM_H) + 1,
        pg.locator("#lsTableWrap tbody tr").count())
    pg.screenshot(path=os.path.join(DOCS, "tab5-lumpsum-live.png"), full_page=True)
    pg.click('#lsChannel [data-channel="방카"]')
    pg.wait_for_timeout(600)
    chk("live 탭5 방카 전환 카드 8개", pg.locator(".ls-card").count() == 8, pg.locator(".ls-card").count())
    chk("live 탭5 방카 전환 KB 카드", pg.locator('.ls-card[data-id="ls36"]').count() == 1)
    chk(f"live 탭5 방카 5년차 표 {len(LS_BANK_H)}+1행",
        pg.locator("#lsTableWrap tbody tr").count() == len(LS_BANK_H) + 1,
        pg.locator("#lsTableWrap tbody tr").count())
    pg.screenshot(path=os.path.join(DOCS, "tab5-lumpsum-banka-live.png"), full_page=True)
    pg.click('#lsChannel [data-channel="대면"]')
    pg.wait_for_timeout(400)

    # ---------- 탭 6 : 국내 매월 적립형 연금 ----------
    pg.click('#tabbar .tab[data-tab="monthly"]')
    pg.wait_for_timeout(800)
    chk("live 탭6 패널", pg.locator("#tab-monthly").is_visible())
    sm6 = pg.locator("#moSummary").inner_text().replace("\n", " ")
    chk("live 탭6 요약(보험나이·총납입)", "45세" in sm6 and "120,000,000원" in sm6, sm6[:120])
    chk("live 탭6 TOP3 3장", pg.locator(".mo-top-card").count() == 3, pg.locator(".mo-top-card").count())
    chk("live 탭6 1위 IBK 1,371,627원", "1,371,627원" in pg.locator("#moTop3").inner_text())
    res6 = {r["id"]: r for r in pg.evaluate("window.__monthlyTab.results()")}
    chk("live 탭6 9사 계산(미충족 2)", len(res6) == 9 and sum(1 for r in res6.values() if not r["valid"]) == 2)
    chk("live 탭6 상세표 20행", pg.locator("#moTable tbody tr").count() == 20, pg.locator("#moTable tbody tr").count())
    chk("live 탭6 안내장 표", pg.locator("#moSheetTable tbody tr").count() == 16,
        pg.locator("#moSheetTable tbody tr").count())
    pg.screenshot(path=os.path.join(DOCS, "tab6-monthly-live.png"), full_page=True)
    pg.emulate_media(media="print")
    pg.wait_for_timeout(400)
    chk("live 탭6 인쇄 안내장만", pg.locator("#moSheetBody").is_visible() and
        not pg.locator("#tab-compare").is_visible())
    pdf6 = os.path.join(DOCS, "tab6-report-live.pdf")
    pg.pdf(path=pdf6, format="A4", print_background=True,
           margin={"top": "9mm", "bottom": "9mm", "left": "10mm", "right": "10mm"})
    pg.emulate_media(media="screen")
    import fitz
    d6 = fitz.open(pdf6)
    chk("live 탭6 PDF 1장", d6.page_count == 1, d6.page_count)
    t6 = d6[0].get_text().replace("\n", "").replace(" ", "")
    chk("live 탭6 PDF 제목·금액", "국내매월적립형연금비교제안서" in t6 and "1,371,627원" in t6, t6[:120])
    d6[0].get_pixmap(dpi=105).save(os.path.join(DOCS, "tab6-report-page-live.png"))
    mp.click('#tabbar .tab[data-tab="lumpsum"]')
    mp.wait_for_timeout(700)
    chk("live 모바일 탭5 계산(대면)", "395,095원" in mp.locator("#lsSummary").inner_text(),
        mp.locator("#lsSummary").inner_text()[:120])
    chk("live 모바일 탭5 판매채널 5버튼", mp.locator("#lsChannel .seg-btn").count() == 5)
    mp.screenshot(path=os.path.join(DOCS, "tab5-lumpsum-mobile-live.png"), full_page=True)
    mp.click('#tabbar .tab[data-tab="monthly"]')
    mp.wait_for_timeout(800)
    chk("live 모바일 탭6 가로스크롤 없음", mp.evaluate("document.documentElement.scrollWidth") <= 400,
        mp.evaluate("document.documentElement.scrollWidth"))
    chk("live 모바일 탭6 요약", "120,000,000원" in mp.locator("#moSummary").inner_text())
    mp.screenshot(path=os.path.join(DOCS, "tab6-monthly-mobile-live.png"), full_page=True)
    chk("live 콘솔 에러 없음", not errs, errs[:4])
    b.close()
print("=== %d checks, %d failed ===" % (len(res), sum(1 for r in res if not r[1])))
