/* 든든파트너스 · 탭 2 — 해외 유배당 4종 시뮬레이터 (2026년 4Q FAINBRIDGE 백데이터)
 *
 * 데이터: data/intl-2026q4.js (window.INTL_DATA_2026Q4)
 *   · FAINBRIDGE 「유배당 핵심 4종 비교 2026년 4Q」 5년납·2년납 PDF(각 6페이지)의
 *     가입설계서 기준(p.1~2) · 실납입액 기준 선납 O(p.3~4) · 실납입액 기준 선납 X(p.5~6) 값을 그대로 옮겼다.
 *   · PDF는 가입기준 만 40세 · 총 보험료 $100,000(2년납 연 $50,000 / 5년납 연 $20,000)이다.
 *
 * 계산 규칙
 *  · 비례계수 ratio = 총 보험료 ÷ $100,000  (입력한 총 보험료가 바뀌면 모든 금액에 같은 비율 적용)
 *  · 총 실납입액 = PDF 실납입액(기준별) × ratio   (가입설계서 기준 = 총 보험료 = $100,000)
 *  · 해약환급금·확정 해약환급금·인출누적·잔여환급금·인출+잔여·손익분기점 금액 = PDF 값 × ratio
 *  · 환급률 = (해약환급금 또는 인출+잔여) ÷ 총 실납입액 × 100  → ratio 가 약분되어 PDF 표의 환급률과 같아진다
 *  · IRR   = 연차별 납입(선납 O 는 t=0 1회, 그 외는 납입기간 균등) · 인출 · 잔여환급금의 내부수익률
 *  · 역산   = 목표 원화예산 ÷ 환율을 총 실납입액으로 두고 총 보험료를 PDF 실납입액 기준으로 역산
 *  · AXA WealthAhead II 는 단종 — 2026년 4Q 비교 대상에서 빠지고 하단 접기 영역에 회색 뱃지로만 보존한다.
 */
(function () {
  'use strict';

  var DATA = window.INTL_DATA_2026Q4 || { meta: {}, products: [], terms: {}, discontinued: {} };
  var META = window.INTL_META || {};
  var STORE = 'ddp-intl-v2';
  var LEGACY_STORE = 'ddp-intl-v1';
  var MAX_COMPARE = 4;
  var BASE_PREMIUM = 100000;
  var SURR_YEARS = [5, 10, 20, 30, 40, 50, 60, 80];
  var WITHDRAW_PLANS = ['none', '5', '10', '15', '20', '25'];
  var BASES = ['base', 'prepayO', 'prepayX'];

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function num(v, d) {
    var n = parseFloat(String(v == null ? '' : v).replace(/[^0-9.\-]/g, ''));
    return isFinite(n) ? n : (d || 0);
  }
  function fmtUSD(v) {
    if (v == null || !isFinite(v)) return '-';
    return '$' + Math.round(v).toLocaleString('en-US');
  }
  function fmtKRW(usd, rate) { return '₩' + Math.round(usd * rate).toLocaleString('ko-KR'); }
  function fmtPct(v) {
    if (v == null || !isFinite(v)) return '-';
    return v.toLocaleString('ko-KR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
  }
  function fmtRatio(r) {
    return '×' + r.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  var state = {
    mode: 'forward', term: 2, totalPremium: 100000, budget: 100000000,
    basis: 'prepayO', withdrawal: 'none', rateMode: 'auto', rateManual: 1350
  };

  function load() {
    try {
      var raw = localStorage.getItem(STORE);
      if (raw) {
        var s = JSON.parse(raw);
        if (s && typeof s === 'object') {
          state.mode = s.mode === 'reverse' ? 'reverse' : 'forward';
          state.term = num(s.term, 2) === 5 ? 5 : 2;
          var tp = num(s.totalPremium, 100000);
          state.totalPremium = tp > 0 ? tp : 100000;
          state.budget = num(s.budget, 100000000) || 100000000;
          if (BASES.indexOf(s.basis) >= 0) state.basis = s.basis;
          var w = String(s.withdrawal == null ? 'none' : s.withdrawal);
          if (WITHDRAW_PLANS.indexOf(w) >= 0) state.withdrawal = w;
          state.rateMode = s.rateMode === 'manual' ? 'manual' : 'auto';
          state.rateManual = num(s.rateManual, 1350) || 1350;
        }
      } else {
        /* 구버전(ddp-intl-v1) 설정 → 새 구조로 1회 이전 */
        var oldRaw = localStorage.getItem(LEGACY_STORE);
        if (oldRaw) {
          var o = JSON.parse(oldRaw) || {};
          state.mode = o.mode === 'reverse' ? 'reverse' : 'forward';
          state.term = num(o.term, 2) === 5 ? 5 : 2;
          var ann = num(o.premium, 0);
          if (ann > 0) state.totalPremium = Math.round(ann * state.term);
          state.budget = num(o.budget, 100000000) || 100000000;
          state.basis = o.prepay === false ? 'prepayX' : 'prepayO';
          var map = { none: 'none', '5yr': '5', '10yr': '10', '20yr': '20', '5': '5', '10': '10', '20': '20' };
          state.withdrawal = map[String(o.withdrawal)] || 'none';
          state.rateMode = o.rateMode === 'manual' ? 'manual' : 'auto';
          state.rateManual = num(o.rateManual, 1350) || 1350;
        }
      }
    } catch (e) { /* 저장값 없음/손상 → 기본값 */ }
  }
  function save() {
    try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) { /* 무시 */ }
  }

  /* ---------- 환율 ---------- */
  function exRate() {
    if (state.rateMode === 'manual') return num(state.rateManual, 1350) || 1350;
    var app = window.APP_CUSTOMER;
    if (app && app.fx) {
      var v = app.fx();
      if (v) return v;
    }
    var fx = window.APP_FX;
    return fx && fx.rate ? fx.rate : 1350;
  }

  function applyCustomer(d) {
    var c = (d && d.customer) || {};
    if (!c.fxRate) return;
    if (c.fxAuto === false) {
      state.rateMode = 'manual';
      state.rateManual = Math.round(c.fxRate);
      state.syncedFx = true;
    } else if (state.syncedFx) {
      state.rateMode = 'auto';
      state.syncedFx = false;
    } else {
      return;
    }
    syncSeg('#intlRateMode', 'rate', state.rateMode);
    render();
  }

  function syncSeg(sel, key, val) {
    $$(sel + ' .seg-btn').forEach(function (b) { b.classList.toggle('is-on', b.dataset[key] === String(val)); });
  }

  /* ---------- 데이터 접근 ---------- */
  function termOf(term) { return DATA.terms[String(term)] || DATA.terms['2'] || null; }
  function metaOf(pid) { return META[pid] || {}; }
  function titleOf(pid) {
    var m = metaOf(pid);
    return { name: m.name || pid, product: m.product || '' };
  }
  function basisName(basis) {
    if (basis === 'base') return '가입설계서 기준';
    if (basis === 'prepayO') return '실납입액 기준 · 선납 O';
    return '실납입액 기준 · 선납 X';
  }
  function basisShort(basis) {
    if (basis === 'base') return '가입설계서';
    if (basis === 'prepayO') return '선납 O';
    return '선납 X';
  }
  function summaryBasis(basis) {
    if (basis === 'base') return '가입설계서 기준';
    if (basis === 'prepayO') return '실납입액 · 선납 O';
    return '실납입액 · 선납 X';
  }
  function planName(plan) {
    if (plan === 'none') return '거치(인출 없음)';
    return plan + '년차 말부터 인출';
  }

  function ratioOf(totalPremium) { return Math.max(0, num(totalPremium, 0)) / BASE_PREMIUM; }

  /* 한 상품의 계산 컨텍스트 — 모든 금액은 PDF $100,000 기준값 × ratio */
  function calcFor(pid, term, totalPremium, basis) {
    var td = termOf(term);
    if (!td) return null;
    var paidPlans = td.paid[pid] || {};
    var paidBase = paidPlans[basis] != null ? paidPlans[basis] : 100000;
    var ratio = ratioOf(totalPremium);
    var be = (td.breakeven && td.breakeven[pid]) || null;
    return {
      pid: pid, term: term, basis: basis, td: td, ratio: ratio,
      totalPremium: totalPremium, paidBase: paidBase,
      totalActual: paidBase * ratio,
      annualPremium: td.annualPremium * ratio,
      breakeven: be
    };
  }

  /* 통화(보험연도)별 한 줄 — 거치형은 해약환급금, 인출 시나리오는 인출누적·잔여환급금·합계 */
  function rowFor(c, plan, year) {
    var td = c.td, pid = c.pid, ratio = c.ratio, paidBase = c.paidBase;
    var out = { year: year, available: false, g: null, sv: null, acc: 0, total: null, yieldPct: null, hasAcc: false };

    function fromSurrender() {
      var cell = td.surrender[pid] && td.surrender[pid][String(year)];
      if (!cell || cell.sv == null) return null;
      var sv = cell.sv * ratio;
      return {
        available: true, g: cell.g != null ? cell.g * ratio : null, sv: sv, acc: 0,
        total: sv, yieldPct: paidBase > 0 ? cell.sv / paidBase * 100 : null, hasAcc: false
      };
    }

    if (plan === 'none') {
      var r0 = fromSurrender();
      if (r0) { out = Object.assign(out, r0); }
      return out;
    }

    var start = parseInt(plan, 10);
    if (year < start) {
      var r1 = fromSurrender();
      if (r1) { out = Object.assign(out, r1); }
      return out;
    }

    var pd = td.withdrawals[pid] && td.withdrawals[pid][plan];
    var r = pd && pd.rows ? pd.rows[String(year)] : null;
    if (!r || r[0] == null || r[1] == null || r[2] == null) return out;
    out.available = true;
    out.acc = r[0] * ratio;
    out.sv = r[1] * ratio;
    out.total = r[2] * ratio;
    out.g = null;
    out.hasAcc = true;
    out.yieldPct = paidBase > 0 ? r[2] / paidBase * 100 : null;
    return out;
  }

  /* 시점별 환급률(%) — 표에 없는 연도는 가까운 연도 사이 선형 보간 */
  function yieldAt(c, plan, year) {
    var exact = rowFor(c, plan, year);
    if (exact.available && exact.yieldPct != null) return exact.yieldPct;

    var years = SURR_YEARS.slice();
    var pd = c.td.withdrawals[c.pid] && c.td.withdrawals[c.pid][plan];
    if (pd && pd.rows) {
      Object.keys(pd.rows).forEach(function (y) {
        var n = parseInt(y, 10);
        if (years.indexOf(n) < 0) years.push(n);
      });
    }
    years.sort(function (a, b) { return a - b; });

    var lo = null, hi = null;
    years.forEach(function (y) {
      if (y === year) return;
      var r = rowFor(c, plan, y);
      if (!r.available || r.yieldPct == null) return;
      if (y < year && (lo == null || y > lo.y)) lo = { y: y, v: r.yieldPct };
      if (y > year && (hi == null || y < hi.y)) hi = { y: y, v: r.yieldPct };
    });
    if (lo && hi) return lo.v + (hi.v - lo.v) * (year - lo.y) / (hi.y - lo.y);
    if (lo) return lo.v;
    if (hi) return hi.v;
    return null;
  }

  function annualWithdrawalOf(c, plan) {
    if (plan === 'none') return 0;
    var pd = c.td.withdrawals[c.pid] && c.td.withdrawals[c.pid][plan];
    return pd && pd.annual != null ? pd.annual * c.ratio : 0;
  }

  /* 내부수익률(%) — 비례계수가 바뀌어도 불변 */
  function irrFor(c, plan, year, finalSv) {
    if (finalSv == null || !isFinite(finalSv) || finalSv <= 0) return '-';
    var term = c.term, totalActual = c.totalActual;
    if (!(totalActual > 0)) return '-';
    var cf = [];
    var t;
    for (t = 0; t <= year; t++) cf.push(0);
    if (c.basis === 'prepayO') {
      cf[0] -= totalActual;
    } else {
      var ap = totalActual / term;
      for (t = 0; t < term && t <= year; t++) cf[t] -= ap;
    }
    var startYear = plan === 'none' ? null : parseInt(plan, 10);
    if (startYear) {
      var w = annualWithdrawalOf(c, plan);
      for (t = startYear; t <= year; t++) cf[t] += w;
    }
    cf[year] += finalSv;

    var guess = 0.05, npv = 0, dnpv = 0, it, k;
    for (it = 0; it < 80; it++) {
      npv = 0; dnpv = 0;
      for (k = 0; k <= year; k++) {
        var base = 1 + guess;
        if (base <= 0) base = 1e-6;
        npv += cf[k] / Math.pow(base, k);
        dnpv -= k * cf[k] / Math.pow(base, k + 1);
      }
      if (Math.abs(npv) < 1e-6) break;
      if (!isFinite(dnpv) || dnpv === 0) break;
      guess -= npv / dnpv;
      if (guess <= -0.99) { guess = -0.99; break; }
      if (guess > 10) { guess = 10; break; }
    }
    return (guess * 100).toFixed(1) + '%';
  }

  /* 역산: 목표 총 실납입액(USD)이 되도록 하는 총 보험료 (= 실납입액 ÷ 실납입액비율) */
  function totalPremiumForTargetPaid(pid, term, targetUsd, basis) {
    var td = termOf(term);
    if (!td) return 0;
    var paidPlans = td.paid[pid] || {};
    var paidBase = paidPlans[basis] != null ? paidPlans[basis] : 100000;
    if (!(paidBase > 0)) return 0;
    return targetUsd * BASE_PREMIUM / paidBase;
  }

  function activeProducts() { return (DATA.products || []).slice(); }
  function discontinuedProducts(term) {
    var out = [];
    if (term !== 2) return out;
    var disc = DATA.discontinued || {};
    Object.keys(disc).forEach(function (pid) {
      var t = disc[pid].terms && disc[pid].terms[String(term)];
      if (t) out.push(pid);
    });
    return out;
  }

  /* 단종 상품(AXA)도 같은 구조로 계산 — 데이터에 있는 연도/시나리오만 표시 */
  function calcDiscontinued(pid, term, totalPremium, basis) {
    var d = (DATA.discontinued || {})[pid];
    if (!d) return null;
    var td = d.terms && d.terms[String(term)];
    if (!td) return null;
    var paidPlans = td.paid || {};
    var paidBase = paidPlans[basis] != null ? paidPlans[basis] : (paidPlans.base || 100000);
    var ratio = ratioOf(totalPremium);
    return {
      pid: pid, term: term, basis: basis, td: td, ratio: ratio, discontinued: true,
      totalPremium: totalPremium, paidBase: paidBase,
      totalActual: paidBase * ratio,
      annualPremium: td.annualPremium * ratio,
      breakeven: null
    };
  }

  /* ---------- 카드 렌더 ---------- */
  function cardHtml(c, opts) {
    var pid = c.pid;
    var meta = metaOf(pid);
    var t = titleOf(pid);
    var term = c.term;
    var rate = opts.rate;
    var mode = opts.mode;
    var plan = opts.plan;
    var isDisc = !!c.discontinued;

    var dataRows = '';
    if (!isDisc) {
      dataRows +=
        '<li><span>총 보험료 (명목, ' + term + '년납)</span><b data-k="premium">' + fmtUSD(c.totalPremium) + '</b></li>' +
        '<li><span>연간 보험료</span><b data-k="annual">' + fmtUSD(c.annualPremium) + '</b></li>';
      if (c.breakeven) {
        var beT = c.breakeven.total, beC = c.breakeven.confirmed;
        if (beT) dataRows += '<li><span>총 손익분기점</span><b data-k="breakeven">' + beT[0] + '년차 · ' + fmtUSD(beT[1] * c.ratio) + '</b></li>';
        if (beC) dataRows += '<li><span>확정 손익분기점</span><b data-k="breakevenG">' + beC[0] + '년차 · ' + fmtUSD(beC[1] * c.ratio) + '</b></li>';
      }
    } else {
      dataRows +=
        '<li><span>총 보험료 (명목, ' + term + '년납)</span><b data-k="premium">' + fmtUSD(c.totalPremium) + '</b></li>' +
        '<li><span>연간 보험료</span><b data-k="annual">' + fmtUSD(c.annualPremium) + '</b></li>' +
        '<li><span>상태</span><b class="muted">단종 · 참고용</b></li>';
    }

    var summaryBlock;
    if (mode === 'forward' && !isDisc) {
      summaryBlock =
        '<div class="intl-total"><span>총 실납입액 <em>(' + esc(summaryBasis(c.basis)) + ')</em></span>' +
        '<b data-k="totalActual">' + fmtUSD(c.totalActual) + '</b>' +
        '<small data-k="totalActualKrw">(' + fmtKRW(c.totalActual, rate) + ')</small></div>' +
        '<div class="ratio-line"><span>PDF 기준 ' + fmtUSD(c.paidBase) + '</span><b data-k="ratio">' + fmtRatio(c.ratio) + ' 비례 환산</b></div>';
    } else {
      summaryBlock =
        '<div class="intl-total"><span>' + (isDisc ? '총 실납입액 (단종 · 기존 기준)' : '총 보험료 (역산)') + '</span>' +
        '<b data-k="nominal">' + fmtUSD(c.totalPremium) + '</b>' +
        '<small data-k="nominalKrw">(' + fmtKRW(c.totalPremium, rate) + ')</small></div>' +
        '<div class="ratio-line"><span>총 실납입액</span><b data-k="totalActual">' + fmtUSD(c.totalActual) + '</b></div>' +
        '<div class="ratio-line"><span>환산 기준</span><b data-k="ratio">' + fmtRatio(c.ratio) + ' × $100,000</b></div>';
    }

    // 인출 시나리오 박스
    var withdrawBlock = '';
    if (plan !== 'none') {
      var wAnnual = annualWithdrawalOf(c, plan);
      var wPct = c.totalActual > 0 && wAnnual > 0 ? (wAnnual / c.totalActual * 100).toFixed(1) + '%' : '-';
      withdrawBlock = '<div class="withdraw-box">' +
        '<div><b>' + plan + '년차 말부터 인출</b><small>(연 ' + fmtUSD(wAnnual) + ' · 실납입 대비 연 ' + wPct + ')</small></div>' +
        '<div class="right"><b data-k="annualWithdrawal">' + (wAnnual > 0 ? fmtUSD(wAnnual) : '-') + '</b>' +
        '<small>' + (wAnnual > 0 ? fmtKRW(wAnnual, rate) : '-') + '</small></div></div>';
    }

    // 표
    var rows = [];
    var head;
    if (plan === 'none') {
      SURR_YEARS.forEach(function (y) {
        if (isDisc) { if (rowFor(c, plan, y).available) rows.push(y); }
        else rows.push(y);
      });
      head = '<tr><th>경과</th><th>확정</th><th>예상 환급금</th><th>환급률·IRR</th></tr>';
    } else {
      var pd = c.td.withdrawals[pid] && c.td.withdrawals[pid][plan];
      if (pd && pd.rows) {
        Object.keys(pd.rows).map(Number).sort(function (a, b) { return a - b; }).forEach(function (y) { rows.push(y); });
      }
      head = '<tr><th>경과</th><th>인출누적</th><th>잔여환급금</th><th>인출+잔여</th><th>환급률·IRR</th></tr>';
    }

    var body = rows.map(function (y) {
      var r = rowFor(c, plan, y);
      var svTx = r.available ? fmtUSD(r.sv) : '-';
      var irr = r.available ? irrFor(c, plan, y, r.sv) : '-';
      var yieldTx = r.available && r.yieldPct != null ? fmtPct(r.yieldPct) : '-';
      if (plan === 'none') {
        return '<tr data-year="' + y + '">' +
          '<th scope="row">' + y + '년</th>' +
          '<td class="g" data-k="g-' + y + '">' + (r.available && r.g != null ? fmtUSD(r.g) : '-') + '</td>' +
          '<td data-k="sv-' + y + '">' + svTx + '</td>' +
          '<td class="yield"><span data-k="yield-' + y + '">' + yieldTx + '</span>' +
          '<small data-k="irr-' + y + '">' + irr + '</small></td>' +
          '</tr>';
      }
      return '<tr data-year="' + y + '">' +
        '<th scope="row">' + y + '년</th>' +
        '<td class="acc" data-k="acc-' + y + '">' + (r.available && r.acc > 0 ? fmtUSD(r.acc) : '-') + '</td>' +
        '<td class="sv" data-k="sv-' + y + '">' + svTx + '</td>' +
        '<td class="tot" data-k="total-' + y + '">' + (r.available ? fmtUSD(r.total) : '-') + '</td>' +
        '<td class="yield"><span data-k="yield-' + y + '">' + yieldTx + '</span>' +
        '<small data-k="irr-' + y + '">' + irr + '</small></td>' +
        '</tr>';
    }).join('');

    var tableBlock = '<div class="intl-table-wrap"><table class="yield-table"><thead>' + head + '</thead><tbody>' + body + '</tbody></table></div>';

    var badge = isDisc
      ? '<span class="disc-badge">단종</span>'
      : '<span class="term-badge">' + term + '년납</span>';

    var actionLine = isDisc
      ? '<p class="disc-note">단종 상품 — 비교표 담기 대상에서 제외됩니다. (2년납 거치·5년차 말부터 인출 자료만 보존)</p>'
      : '<button type="button" class="btn btn-gold btn-add" data-add="' + pid + '">+ 비교표에 담기</button>';

    var recLine = (!isDisc && meta.recommend) ? '<p class="intl-rec">' + esc(meta.recommend) + '</p>' : '';

    return '<article class="intl-card comp-' + pid + (isDisc ? ' is-discontinued' : '') + '" data-company="' + pid + '">' +
      '<header class="intl-card-head">' +
      '<div class="titles"><h3>' + esc(t.name) + '</h3><p>' + esc(t.product) + '</p></div>' +
      badge +
      '</header>' +
      '<ul class="data-list">' + dataRows + '</ul>' +
      '<div class="intl-summary">' + summaryBlock + '</div>' +
      withdrawBlock +
      tableBlock +
      actionLine +
      recLine +
      '</article>';
  }

  /* ---------- 렌더 ---------- */
  function rateText() {
    var r = exRate();
    if (state.rateMode === 'manual') {
      return '적용 환율: ' + r.toLocaleString('ko-KR', { maximumFractionDigits: 2 }) + ' 원 / 1 USD (수동 적용)';
    }
    var fx = window.APP_FX || {};
    var today = new Date();
    var dateStr = today.getFullYear() + '.' + String(today.getMonth() + 1).padStart(2, '0') + '.' + String(today.getDate()).padStart(2, '0');
    var rateStr = r.toLocaleString('ko-KR', { maximumFractionDigits: 2 });
    return '적용 환율: ' + rateStr + ' 원 / 1 USD (기준일: ' + dateStr + (fx.fetched ? ')' : ' · 임시)');
  }

  var lastCalc = {};

  function render() {
    var term = state.term;
    var plan = state.withdrawal;
    var mode = state.mode;
    var rate = exRate();
    var totalPremium = state.totalPremium;
    var budgetKrw = state.budget;

    var rateLabel = $('#intlRateLabel');
    if (rateLabel) rateLabel.textContent = rateText();
    var basisLabel = $('#intlQuarterLabel');
    if (basisLabel) basisLabel.textContent = (DATA.meta && DATA.meta.basisNote) || '2026년 4Q FAINBRIDGE 기준 (총 $100,000 대비 비례 환산)';

    // 입력 표시
    var premInput = $('#intlPremium');
    if (premInput && document.activeElement !== premInput) premInput.value = Math.round(totalPremium).toLocaleString('en-US');
    var budInput = $('#intlBudget');
    if (budInput && document.activeElement !== budInput) budInput.value = Math.round(budgetKrw).toLocaleString('en-US');
    var manInput = $('#intlRateManual');
    if (manInput && document.activeElement !== manInput) manInput.value = Math.round(state.rateManual).toLocaleString('en-US');

    $('#intlPremiumWrap').hidden = mode !== 'forward';
    $('#intlBudgetWrap').hidden = mode !== 'reverse';
    $('#intlManualWrap').hidden = state.rateMode !== 'manual';

    // 요약
    if (mode === 'forward') {
      $('#intlSummaryLabel').textContent = '총 보험료 (명목 · ' + term + '년납, PDF $100,000 기준)';
      $('#intlSummaryValue').textContent = fmtUSD(totalPremium);
    } else {
      $('#intlSummaryLabel').textContent = '목표 총 실납입액 (입력 예산 USD 환산)';
      $('#intlSummaryValue').textContent = fmtUSD(budgetKrw / rate);
    }
    var ratioLabel = $('#intlRatioLabel');
    if (ratioLabel) {
      ratioLabel.textContent = mode === 'forward'
        ? fmtRatio(ratioOf(totalPremium)) + ' (총 보험료 ÷ $100,000)'
        : '상품별 상이 (역산)';
    }

    var sel = $('#intlWithdrawal');
    if (sel) sel.value = plan;

    // 판매중 4종 카드
    var grid = $('#intlGrid');
    lastCalc = {};
    var active = activeProducts();
    grid.classList.toggle('cols-4', active.length === 4);
    grid.innerHTML = active.map(function (pid) {
      var tp = totalPremium;
      if (mode === 'reverse') tp = totalPremiumForTargetPaid(pid, term, budgetKrw / rate, state.basis);
      var c = calcFor(pid, term, tp, state.basis);
      lastCalc[pid] = c;
      return cardHtml(c, { term: term, rate: rate, mode: mode, plan: plan });
    }).join('');

    // 단종 상품(AXA) — 하단 접기
    var discWrap = $('#intlDisc');
    var discGrid = $('#intlDiscGrid');
    var discIds = discontinuedProducts(term);
    if (discWrap && discGrid) {
      if (discIds.length) {
        discWrap.hidden = false;
        discGrid.innerHTML = discIds.map(function (pid) {
          var tp = mode === 'reverse'
            ? (function () {
                var d = DATA.discontinued[pid];
                var td = d.terms[String(term)];
                var pb = (td.paid && td.paid[state.basis]) || 100000;
                return (budgetKrw / rate) * BASE_PREMIUM / pb;
              })()
            : totalPremium;
          var c = calcDiscontinued(pid, term, tp, state.basis);
          lastCalc[pid] = c;
          var dPlan = (plan === 'none' || plan === '5') ? plan : 'none';
          return cardHtml(c, { term: term, rate: rate, mode: mode, plan: dPlan });
        }).join('');
      } else {
        discWrap.hidden = true;
        discGrid.innerHTML = '';
      }
    }

    save();
    if (window.PENSION_COMPARE_SOURCES) window.PENSION_COMPARE_SOURCES.changed('intl');
  }

  /* ---------- 비교표에 담기 ---------- */
  function scenarioForConversion(plan) {
    return plan === 'none' ? '10' : plan;
  }

  function comparePayload(pid) {
    var term = state.term;
    var rate = exRate();
    var totalPremium = state.mode === 'reverse'
      ? totalPremiumForTargetPaid(pid, term, state.budget / rate, state.basis)
      : state.totalPremium;
    var c = calcFor(pid, term, totalPremium, state.basis);
    if (!c) return { error: '상품 데이터를 찾지 못했습니다' };
    var t = titleOf(pid);
    var meta = metaOf(pid);
    var scenario = scenarioForConversion(state.withdrawal);
    var startYear = parseInt(scenario, 10);

    var y5 = yieldAt(c, scenario, 5);
    var y10 = yieldAt(c, scenario, 10);
    var y15 = yieldAt(c, scenario, 15);
    var y20 = yieldAt(c, scenario, 20);
    var yStart = yieldAt(c, scenario, startYear);

    var wAnnual = annualWithdrawalOf(c, scenario);
    var payoutMonthly = Math.round(wAnnual * rate / 12 / 1000) * 1000;
    var monthly = Math.round((c.totalActual / term / 12) * rate / 1000) * 1000;

    var cust = window.__pensionApp ? window.__pensionApp.getState().customer : {};
    var startAge = cust && cust.retireAge ? Math.round(num(cust.retireAge, 65)) : 65;

    var scenarioName = scenario + '년말 인출';

    var tags = (meta.tags || ['해외유배당', '달러자산']).slice(0, 3);
    tags.push(scenario + '년말 인출');
    tags.push(state.basis === 'prepayO' ? '선납 O' : (state.basis === 'prepayX' ? '선납 X' : '가입설계서'));

    var caution = '2026년 4Q FAINBRIDGE 기준(총 $100,000 대비 비례 환산 · ' + basisName(c.basis) + '). ' +
      '실납입 기준 월 환산(' + fmtUSD(c.totalActual / term / 12) + '/월). ' + scenarioName + ' 시나리오, 개시 ' + startYear + '년 차.';
    if (state.withdrawal === 'none') caution += ' 거치형 선택 → 10년말 인출 시나리오로 환산했습니다.';
    caution += ' 15년 값은 10·20년 보간값입니다. 해외 상품은 환율·약관 확인 필요.';

    return {
      sourceKey: 'intl:' + pid + ':' + term + ':' + scenario,
      name: t.name + ' ' + t.product + ' · ' + term + '년납 · ' + scenarioName,
      type: '해외 유배당저축(달러)',
      currency: 'KRW',
      monthly: monthly,
      payYears: term,
      startAge: startAge,
      payoutType: state.withdrawal === 'none' ? '거치 후 종신' : '종신',
      payoutMonthly: payoutMonthly,
      rates: { y5: y5 || 0, y10: y10 || 0, y15: y15 || 0, y20: y20 || 0, start: yStart || 0 },
      tags: tags,
      caution: caution,
      recommend: meta.recommend || '',
      color: meta.color || '#C9A24D'
    };
  }

  /* 탭 ① 상단 [다른 탭 상품 바로 담기] 버튼 — 지금 납입기간에 보이는 판매중 4종 */
  function quickOptions() {
    var term = state.term;
    return activeProducts().map(function (pid) {
      var t = titleOf(pid);
      var meta = metaOf(pid);
      var scenario = scenarioForConversion(state.withdrawal);
      return {
        label: meta.quickLabel || t.name,
        note: term + '년납',
        title: t.name + ' ' + t.product + ' · ' + term + '년납 · 현재 조건',
        key: function () { return 'intl:' + pid + ':' + term + ':' + scenario; },
        payload: function () {
          var built = comparePayload(pid);
          return built && built.error ? built : { plan: built };
        }
      };
    });
  }

  function addToCompare(pid) {
    var term = state.term;
    var payload = comparePayload(pid);
    var t = titleOf(pid);
    if (!payload || payload.error) {
      if (window.__pensionApp) window.__pensionApp.toast((payload && payload.error) || '지금 조건에서는 담을 수 없습니다');
      return;
    }
    var out = window.__pensionApp.addPlan(payload);
    var toast = window.__pensionApp.toast;
    if (out.mode === 'updated') {
      toast('비교표의 ' + t.name + ' ' + t.product + ' ' + term + '년납을 최신 조건으로 갱신했습니다');
    } else if (out.included) {
      toast(t.name + ' ' + t.product + ' ' + term + '년납을 비교표에 담았습니다 (' + out.count + '/' + MAX_COMPARE + ')');
    } else {
      toast('비교표가 ' + MAX_COMPARE + '개로 가득 찼습니다 · 상품은 담아 두었으니 탭 1에서 선택하세요');
    }
  }

  /* ---------- 초기화 ---------- */
  function bind() {
    // 모드
    $$('#intlMode .seg-btn').forEach(function (b) {
      b.addEventListener('click', function () {
        state.mode = b.dataset.mode;
        syncSeg('#intlMode', 'mode', state.mode);
        render();
      });
    });
    // 납입기간
    $$('#intlTerm .seg-btn').forEach(function (b) {
      b.addEventListener('click', function () {
        state.term = parseInt(b.dataset.term, 10);
        syncSeg('#intlTerm', 'term', state.term);
        render();
      });
    });
    // 실납입 기준(가입설계서 / 선납 O / 선납 X)
    $$('#intlBasis .seg-btn').forEach(function (b) {
      b.addEventListener('click', function () {
        state.basis = b.dataset.basis;
        syncSeg('#intlBasis', 'basis', state.basis);
        render();
      });
    });
    // 인출 시나리오
    $('#intlWithdrawal').addEventListener('change', function (e) {
      state.withdrawal = e.target.value;
      render();
    });
    // 환율 모드
    $$('#intlRateMode .seg-btn').forEach(function (b) {
      b.addEventListener('click', function () {
        state.rateMode = b.dataset.rate;
        state.syncedFx = false;
        syncSeg('#intlRateMode', 'rate', state.rateMode);
        if (state.rateMode === 'auto' && window.APP_CUSTOMER && window.APP_CUSTOMER.update) {
          window.APP_CUSTOMER.update({ fxAuto: true }, 'intl');
        }
        render();
      });
    });
    // 금액 입력 (콤마 자동)
    [['#intlPremium', 'totalPremium'], ['#intlBudget', 'budget'], ['#intlRateManual', 'rateManual']].forEach(function (pair) {
      var el = $(pair[0]);
      el.addEventListener('input', function () {
        var raw = el.value.replace(/[^0-9]/g, '');
        el.value = raw ? parseInt(raw, 10).toLocaleString('en-US') : '';
        state[pair[1]] = raw ? parseInt(raw, 10) : 0;
        render();
      });
    });
    /* 직접 입력한 환율은 입력을 마쳤을 때 탭 ① 상담정보로 올려 보낸다 */
    $('#intlRateManual').addEventListener('change', function () {
      if (state.rateMode !== 'manual' || !state.rateManual) return;
      state.syncedFx = false;
      if (window.APP_CUSTOMER && window.APP_CUSTOMER.update) {
        window.APP_CUSTOMER.update({ fxRate: state.rateManual, fxAuto: false }, 'intl');
      }
    });

    // 비교표에 담기 (위임)
    $('#intlGrid').addEventListener('click', function (e) {
      var btn = e.target.closest ? e.target.closest('[data-add]') : null;
      if (!btn) return;
      addToCompare(btn.dataset.add);
    });

    if (window.APP_FX && window.APP_FX.subscribe) {
      window.APP_FX.subscribe(function () { if (!document.body.dataset.tab || document.body.dataset.tab === 'intl') render(); });
    }
    if (window.APP_CUSTOMER && window.APP_CUSTOMER.on) {
      window.APP_CUSTOMER.on(function (d) {
        if (!d || d.origin === 'intl') return;
        applyCustomer(d);
      });
    }
  }

  function init() {
    load();
    syncSeg('#intlMode', 'mode', state.mode);
    syncSeg('#intlTerm', 'term', state.term);
    syncSeg('#intlBasis', 'basis', state.basis);
    syncSeg('#intlRateMode', 'rate', state.rateMode);
    $('#intlWithdrawal').value = state.withdrawal;
    bind();
    if (window.APP_CUSTOMER && window.APP_CUSTOMER.get) {
      applyCustomer({ origin: 'init', customer: window.APP_CUSTOMER.get() });
    }
    render();
    if (window.PENSION_COMPARE_SOURCES) {
      window.PENSION_COMPARE_SOURCES.register({ tabKey: 'intl', label: '탭 ② 해외 유배당', options: quickOptions });
    }
  }

  window.__intlTab = {
    refresh: function () { render(); },
    state: function () { return JSON.parse(JSON.stringify(state)); },
    rate: exRate,
    data: function () { return DATA; },
    add: function (id) { addToCompare(id); },
    calc: function (id, term, totalPremium, basis) { return calcFor(id, term, totalPremium, basis); }
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
