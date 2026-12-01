/* 든든파트너스 · 탭 6 — 국내 매월 적립형 연금 (확정금리형 변액·비변액 9종)
 *
 * 화면 구성과 계산 방식은 2026-11 기준 공개된 적립형 연금 비교 계산기
 * (wealthvisor-pension.netlify.app)를 그대로 옮겼다.
 *   · 입력: 고객명 · 생년월일(보험나이 자동) · 성별 · 월 납입금액 · 납입년수 · 연금개시 나이
 *   · 출력: 추천 TOP 1~3 · 보험사별 년·월 수령액 차트 · 가입조건 상세 비교표
 *           · KDB 연금선지급 비교 · 비교안내장(A4 인쇄) · 보험사 요율표 설정
 *
 * 계산 원칙 (보험사 요율표 기반)
 *   ① 연금기준액 = 원금 + 납입 중 단리이자(1차 금리) + 거치 단리이자(1차→2차 금리)
 *      - 납입 중: monthly × r1 × 납입년수 × (12×납입년수 + 1) / 2
 *      - 거치 1차: 원금 × r1 × min(거치년수, r1Limit − 납입년수), 2차: 원금 × r2 × 나머지
 *   ② 연금액 = 연금기준액 × (연령구간 기본지급률 × (1 + 장기유지보너스%))
 *   ③ 월 연금 = 연금액 ÷ 12 × 월 환산계수 (보험사별, 원 단위 절사 상품은 절사)
 *   ④ 가입 조건(납입기간·가입/개시연령·최소유지·최소거치·최저월납) 중 하나라도 어긋나면
 *      금액을 만들지 않고 사유를 표시한다.
 *
 * 요율·지급률·보너스 구간은 data/monthly-data.js 가 원본이며,
 * 화면 아래 [보험사 요율표 설정]에서 고쳐 브라우저에 저장할 수 있다.
 */
(function () {
  'use strict';

  var D = window.MONTHLY_DATA || { meta: {}, companies: [] };
  var META = D.meta || {};
  var BASE = D.companies || [];
  var ADVC = META.adv || { rates: [10, 20, 30, 40], varCap: 30, splitFactor: 1.010189, splits: [] };

  var STORE = 'ddp-monthly-input-v1';
  var RATES_STORE = 'ddp-monthly-rates-v1';

  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function parseNum(s) { return Number(String(s == null ? '' : s).replace(/[^0-9.-]/g, '')) || 0; }
  function comma(n) { return Math.round(n).toLocaleString('ko-KR'); }
  function won(n) { return (n == null || !isFinite(n)) ? '—' : comma(n) + '원'; }
  function pct(v, d) { return (v == null || !isFinite(v)) ? '—' : v.toFixed(d == null ? 2 : d) + '%'; }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  /* ---------- 요율·입력 상태 ---------- */
  function loadCompanies() {
    try {
      var raw = localStorage.getItem(RATES_STORE);
      if (raw) {
        var c = JSON.parse(raw);
        if (Array.isArray(c) && c.length === BASE.length) return c;
      }
    } catch (e) { /* 저장본이 깨졌으면 기본 요율 */ }
    return clone(BASE);
  }
  function loadInput() {
    try {
      var raw = localStorage.getItem(STORE);
      if (raw) return JSON.parse(raw);
    } catch (e) { /* 기본값 */ }
    return null;
  }

  var companies = loadCompanies();
  var state = {
    name: '',
    dob: '1981-11-11',
    gender: '남자',
    monthly: 1000000,
    payYears: 10,
    startAge: 65,
    advRate: 20,
    picks: ['kdb', 'ibk', 'im_master']
  };
  (function applySaved() {
    var s = loadInput();
    if (!s) return;
    ['name', 'dob', 'gender', 'monthly', 'payYears', 'startAge', 'advRate'].forEach(function (k) {
      if (s[k] != null && s[k] !== '') state[k] = s[k];
    });
    if (Array.isArray(s.picks) && s.picks.length) state.picks = s.picks;
    state.monthly = Math.max(0, Math.round(parseNum(state.monthly)));
    state.payYears = Math.max(1, Math.round(parseNum(state.payYears)));
    state.startAge = Math.round(parseNum(state.startAge));
    if (state.gender !== '여자') state.gender = '남자';
  })();

  function saveInput() {
    try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) { /* 저장 불가 */ }
  }
  function saveRates() {
    try {
      localStorage.setItem(RATES_STORE, JSON.stringify(companies));
      return true;
    } catch (e) { return false; }
  }

  function toast(msg) {
    if (window.__pensionApp && window.__pensionApp.toast) { window.__pensionApp.toast(msg); return; }
    var el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('is-on');
    setTimeout(function () { el.classList.remove('is-on'); }, 2400);
  }

  /* ---------- 보험나이 (생일 기준 6개월 초과 시 +1세) ---------- */
  function insuranceAge(dobStr, refDate) {
    if (!dobStr) return null;
    var dob = new Date(dobStr + 'T00:00:00');
    if (isNaN(dob.getTime())) return null;
    var years = refDate.getFullYear() - dob.getFullYear();
    var months = refDate.getMonth() - dob.getMonth();
    var days = refDate.getDate() - dob.getDate();
    if (days < 0) months -= 1;
    if (months < 0) { years -= 1; months += 12; }
    return Math.max(0, months >= 6 ? years + 1 : years);
  }
  function ymd(d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  /* ---------- 탭 ① 상담정보 연동 (고객명 · 생년월일 · 개시나이) ---------- */
  /* 생년월일이 있어야 보험나이가 정확히 나오므로, 나이만 있는 경우는 이 탭에서 생년월일을 직접 받는다. */
  function applyCustomer(d) {
    var c = (d && d.customer) || {};
    var changed = false;
    if (c.name !== undefined && !(d.origin === 'init' && !c.name) && String(c.name || '') !== state.name) {
      state.name = String(c.name || '');
      changed = true;
    }
    if (c.birth) {
      var iso = String(c.birth);
      if (/^\d{4}-\d{2}-\d{2}$/.test(iso) && iso !== state.dob) { state.dob = iso; changed = true; }
    }
    if (c.retireAge !== '' && c.retireAge != null) {
      var sa = Math.round(Number(c.retireAge));
      if (sa >= 30 && sa <= 85 && sa !== state.startAge) { state.startAge = sa; changed = true; }
    }
    if (!changed) { renderLinkNote(); return; }
    saveInput();
    syncInputs();
    renderAll();
  }

  /* 탭 ①에서 나이만 받은 경우 — 보험나이는 생년월일이 있어야 정확히 나온다. */
  function renderLinkNote() {
    var el = $('#moLinkNote');
    if (!el) return;
    var c = (window.APP_CUSTOMER && window.APP_CUSTOMER.get) ? window.APP_CUSTOMER.get() : {};
    var age = (c.age === '' || c.age == null) ? null : Math.round(Number(c.age));
    var birth = c.birth || '';
    if (age == null && !birth) { el.hidden = true; el.innerHTML = ''; return; }
    el.hidden = false;
    if (birth) {
      el.innerHTML = '탭 ① 상담정보(' + (age == null ? '' : '<b>' + age + '세</b> · ') + esc(birth) + ')와 연동 중입니다. '
        + '여기서 생년월일·개시나이를 바꾸면 탭 ①에도 함께 저장됩니다.';
    } else {
      el.innerHTML = '탭 ① 상담정보의 나이 <b>' + age + '세</b>는 반영했지만, 이 탭의 보험나이는 생년월일이 있어야 계산됩니다. '
        + '아래 <b>생년월일</b>을 넣으면 탭 ①에도 함께 저장됩니다.';
    }
  }

  /* ---------- 계산 ---------- */
  function calc(comp, p) {
    var totalYears = p.startAge - p.currentAge;
    var deferYears = totalYears - p.payYears;
    var principal = p.monthly * 12 * p.payYears;

    var r1 = comp.r1 / 100;
    var r2 = comp.r2 / 100;
    var intDuringPay = p.monthly * r1 * p.payYears * (12 * p.payYears + 1) / 2;
    var afterPayBase = principal + intDuringPay;

    var limit = comp.r1Limit != null ? comp.r1Limit : 20;
    var d1 = Math.max(0, Math.min(deferYears, limit - p.payYears));
    var d2 = Math.max(0, deferYears - d1);
    var pensionBase = afterPayBase + principal * r1 * d1 + principal * r2 * d2;
    var accumRate = principal > 0 ? (pensionBase / principal) * 100 : 0;

    var minStartAge = comp.minStartAge !== undefined ? comp.minStartAge : (comp.rates.length ? comp.rates[0].minAge : 45);
    var ageRow = null;
    for (var i = 0; i < comp.rates.length; i++) {
      if (p.startAge >= comp.rates[i].minAge && p.startAge <= comp.rates[i].maxAge) { ageRow = comp.rates[i]; break; }
    }
    var condStartAge = Boolean(ageRow) && p.startAge >= minStartAge && p.startAge <= comp.maxStartAge;

    var minEntryAge = 0;
    var maxEntryAge = null;
    var condEntryAge = true;
    if (comp.entryAgeRule === 'start_minus_25_cap_30') {
      minEntryAge = 0;
      maxEntryAge = Math.min(p.startAge - 25, 30);
      condEntryAge = maxEntryAge >= 0 && p.currentAge <= maxEntryAge;
    } else if (comp.entryAgeRule === 'travel_51_to_A_minus_15') {
      minEntryAge = 51;
      maxEntryAge = p.startAge - 15;
      condEntryAge = maxEntryAge >= 51 && p.currentAge >= 51 && p.currentAge <= maxEntryAge;
    }

    var condAge = condStartAge && condEntryAge;
    var condPeriod = totalYears >= comp.minTotalYears;
    var condDefer = deferYears >= comp.minDeferYears;
    var requiredMinMonthly = (comp.minMonthlyByPayYears && comp.minMonthlyByPayYears[p.payYears])
      ? comp.minMonthlyByPayYears[p.payYears] : comp.minMonthly;
    var condMinPay = p.monthly >= requiredMinMonthly;
    var condPayYears = !Array.isArray(comp.allowedPayYears) || !comp.allowedPayYears.length ||
      comp.allowedPayYears.indexOf(p.payYears) >= 0;

    var bonusPct = 0;
    for (var b = 0; b < comp.bonuses.length; b++) {
      if (totalYears >= comp.bonuses[b].minY && totalYears <= comp.bonuses[b].maxY) { bonusPct = comp.bonuses[b].pct; break; }
    }

    var reasons = [];
    if (totalYears <= 0 || deferYears < 0) reasons.push('기간오류');
    if (!condPayYears) reasons.push((comp.allowedPayYears || []).join('·') + '년납만 가능');
    if (!condStartAge) reasons.push('개시연령(' + minStartAge + '~' + comp.maxStartAge + '세)');
    if (!condEntryAge) {
      if (comp.entryAgeRule === 'travel_51_to_A_minus_15') {
        reasons.push(maxEntryAge >= 51 ? ('가입나이(51~' + maxEntryAge + '세)') : '가입불가(개시 66세 이상)');
      } else if (comp.entryAgeRule === 'start_minus_25_cap_30') {
        reasons.push(maxEntryAge >= 0 ? ('가입나이(0~' + maxEntryAge + '세)') : '가입불가(개시 35세 이상)');
      }
    }
    if (!condPeriod) reasons.push('최소유지 ' + comp.minTotalYears + '년');
    if (!condDefer) reasons.push('최소거치 ' + comp.minDeferYears + '년');
    if (!condMinPay) reasons.push('최저 ' + comma(requiredMinMonthly) + '원');

    var deathBase = pensionBase;
    if (comp.deathBaseType === 'max_150_base') deathBase = Math.max(principal * 1.5, pensionBase);
    else if (comp.deathBaseType === 'principal_150') deathBase = principal * 1.5;
    else if (comp.deathBaseType === 'principal_100') deathBase = principal;
    else if (comp.deathBaseType === 'age15_rule') deathBase = p.currentAge < 15 ? principal : pensionBase;

    var out = {
      comp: comp, valid: reasons.length === 0, reason: reasons.join(', '),
      principal: principal, pensionBase: pensionBase, deathBase: deathBase, accumRate: accumRate,
      baseRate: null, bonusPct: bonusPct, effRate: null, annual: null, monthlyPay: null,
      recoverYears: null, recoverAge: null, recoverTotal: null, remainDeath: null,
      cum80: null, cum90: null, cum100: null,
      condAge: condAge, condStartAge: condStartAge, condEntryAge: condEntryAge,
      minEntryAge: minEntryAge, maxEntryAge: maxEntryAge, minStartAge: minStartAge,
      condPeriod: condPeriod, condDefer: condDefer, condMinPay: condMinPay,
      condPayYears: condPayYears, requiredMinMonthly: requiredMinMonthly
    };
    if (!out.valid) return out;

    var baseRate = p.gender === '남자' ? ageRow.male : ageRow.female;
    var effRate = baseRate * (1 + bonusPct / 100);
    var annual = pensionBase * (effRate / 100);
    var rawMonthly = (annual / 12) * comp.monthlyFactor;
    var monthlyPay = comp.truncateMonthly ? Math.floor(rawMonthly) : rawMonthly;

    var recoverYears = annual > 0 ? Math.ceil(principal / annual) : null;
    out.baseRate = baseRate;
    out.effRate = effRate;
    out.annual = annual;
    out.monthlyPay = monthlyPay;
    out.recoverYears = recoverYears;
    out.recoverAge = recoverYears ? p.startAge + recoverYears : null;
    out.recoverTotal = recoverYears ? annual * recoverYears : null;
    out.remainDeath = out.recoverTotal !== null ? Math.max(0, deathBase - out.recoverTotal) : null;
    out.cum80 = p.startAge <= 80 ? annual * (80 - p.startAge + 1) : 0;
    out.cum90 = p.startAge <= 90 ? annual * (90 - p.startAge + 1) : 0;
    out.cum100 = p.startAge <= 100 ? annual * (100 - p.startAge + 1) : 0;
    return out;
  }

  function compute() {
    var ref = new Date();
    var age = insuranceAge(state.dob, ref);
    var useAge = age == null ? 45 : age;
    var totalYears = state.startAge - useAge;
    var deferYears = totalYears - state.payYears;
    var d1 = Math.max(0, Math.min(deferYears, 20 - state.payYears));
    var d2 = Math.max(0, deferYears - d1);
    var principal = state.monthly * 12 * state.payYears;
    var p = {
      name: state.name, gender: state.gender, monthly: state.monthly,
      payYears: state.payYears, startAge: state.startAge, currentAge: useAge, ref: ref
    };
    var results = companies.map(function (c) { return calc(c, p); });
    var bestMonthly = 0;
    var topId = null;
    results.forEach(function (r) {
      if (r.valid && r.monthlyPay > bestMonthly) { bestMonthly = r.monthlyPay; topId = r.comp.id; }
    });
    var startDate = new Date(ref);
    startDate.setFullYear(startDate.getFullYear() + Math.max(0, totalYears));
    return {
      p: p, age: age, useAge: useAge, totalYears: totalYears, deferYears: deferYears,
      d1: d1, d2: d2, principal: principal, results: results, best: bestMonthly,
      topId: topId, startDate: startDate, ref: ref
    };
  }

  /* ---------- 입력 카드 ---------- */
  function renderSummary(c) {
    $('#moToday').textContent = ymd(c.ref);
    var box = $('#moSummary');
    var ageTxt = c.age == null ? '생년월일 입력' : c.age + '세';
    box.innerHTML = [
      ['현재 보험나이', ageTxt],
      ['총 납입금액', won(c.principal)],
      ['개시까지 남은년수', c.totalYears + '년'],
      ['완납 후 거치년수', c.deferYears + '년'],
      ['제1 / 제2금리 적용기간', c.d1 + '년 / ' + c.d2 + '년'],
      ['연금개시 예정일', ymd(c.startDate)]
    ].map(function (row) {
      return '<div class="summary-item"><span>' + row[0] + '</span><b>' + row[1] + '</b></div>';
    }).join('');

    var warn = [];
    if (c.age == null) warn.push('생년월일을 입력하면 보험나이·개시까지 남은년수가 자동 계산됩니다.');
    if (state.payYears < 5 || state.payYears > 20) warn.push('납입년수는 일반적으로 5년 이상 20년 이내로 설정합니다.');
    if (c.deferYears < 5) warn.push('완납 후 거치년수가 ' + c.deferYears + '년입니다. 대부분 상품은 완납 후 최소 5년 거치가 필요합니다.');
    if (c.totalYears <= 0) warn.push('연금개시 나이가 현재 보험나이보다 커야 합니다.');
    var el = $('#moWarn');
    el.textContent = warn.length ? '⚠️ ' + warn.join(' / ') : '';
    el.hidden = !warn.length;
  }

  /* ---------- 추천 TOP 1~3 ---------- */
  function renderTop(c) {
    var box = $('#moTop3');
    var valid = c.results.filter(function (r) { return r.valid; })
      .sort(function (a, b) { return b.monthlyPay - a.monthlyPay; }).slice(0, 3);
    $('#moTopNote').textContent = c.p.startAge + '세 개시 · ' + state.gender + ' 기준';
    if (!valid.length) {
      box.innerHTML = '<div class="mo-empty">현재 입력 조건을 충족하는 상품이 없습니다. 납입년수·연금개시 나이·월 납입금액을 조정해 주세요.</div>';
      return;
    }
    box.innerHTML = valid.map(function (r, idx) {
      var rank = idx + 1;
      var badge = r.comp.productType === '비변액'
        ? '<span class="mo-badge is-teal">비변액</span>' : '<span class="mo-badge is-blue">변액</span>';
      return '' +
        '<div class="mo-top-card' + (rank === 1 ? ' is-rank1' : '') + '" data-id="' + r.comp.id + '">' +
          '<div class="mo-top-head">' +
            '<span class="mo-rank r' + rank + '">' + rank + '위</span>' +
            '<strong>' + esc(r.comp.name) + '</strong>' + badge +
          '</div>' +
          '<div class="mo-top-monthly">월 ' + comma(r.monthlyPay) + '원</div>' +
          '<div class="mo-top-metrics">' +
            '<div><span>년 수령액</span><b>' + comma(r.annual) + '원</b></div>' +
            '<div><span>연금기준액</span><b>' + comma(r.pensionBase) + '원</b></div>' +
            '<div><span>적립률 / 원금회복</span><b>' + pct(r.accumRate, 1) + ' · ' + r.recoverYears + '년</b></div>' +
          '</div>' +
          '<button type="button" class="btn-mini mo-add" data-add="' + r.comp.id + '">탭 ① 비교표에 담기</button>' +
        '</div>';
    }).join('');
  }

  /* ---------- 차트(가로 막대) ---------- */
  function renderBars(c) {
    $('#moChartSub').textContent = c.p.startAge + '세 개시 기준 (' + state.gender + ') · 우측: 년 수령액 / 월 수령액';
    var box = $('#moBars');
    var max = c.best || 1;
    box.innerHTML = c.results.map(function (r) {
      var isTop = r.comp.id === c.topId;
      var w = r.valid ? Math.max(4, (r.monthlyPay / max) * 100) : 0;
      var nameCls = r.comp.is85Allowed ? ' is-85' : '';
      var val = r.valid
        ? '<span class="mo-bar-annual">년 ' + comma(r.annual) + '원</span><span class="mo-bar-monthly">월 ' + comma(r.monthlyPay) + '원</span>'
        : '<span class="mo-bar-none">가입조건 미충족</span><span class="mo-bar-monthly is-muted">—</span>';
      return '' +
        '<div class="mo-bar-row">' +
          '<div class="mo-bar-label' + nameCls + '">' + esc(r.comp.name) +
            (isTop ? ' <span class="mo-badge is-gold">1위</span>' : '') + '</div>' +
          '<div class="mo-bar-track"><div class="mo-bar-fill' + (isTop ? ' is-top' : '') + (r.valid ? '' : ' is-off') + '" style="width:' + w + '%"></div></div>' +
          '<div class="mo-bar-vals">' + val + '</div>' +
        '</div>';
    }).join('');
  }

  /* ---------- 상세 비교표 ---------- */
  function checkCell(ok, text) {
    return ok ? '<span class="mo-yes">YES</span>' : '<span class="mo-no">' + esc(text) + '</span>';
  }
  function renderTable(c) {
    var tbl = $('#moTable');
    var html = '<thead><tr><th class="mo-rowhead">구분</th>';
    c.results.forEach(function (r) {
      var top = r.comp.id === c.topId;
      var typeBadge = r.comp.productType === '비변액'
        ? '<span class="mo-badge is-teal">비변액</span>' : '<span class="mo-badge is-blue">변액</span>';
      html += '<th class="' + (top ? 'is-top' : '') + '">' +
        '<span class="mo-comp' + (r.comp.is85Allowed ? ' is-85' : '') + '">' + esc(r.comp.name) + '</span>' +
        (top ? ' <span class="mo-badge is-gold">1위</span>' : '') +
        '<div class="mo-th-type">' + typeBadge + '</div></th>';
    });
    html += '</tr></thead><tbody>';

    var row = function (title, fn, cls) {
      html += '<tr' + (cls ? ' class="' + cls + '"' : '') + '><th class="mo-rowhead">' + title + '</th>';
      c.results.forEach(function (r) {
        html += '<td class="' + (r.comp.id === c.topId ? 'is-top' : '') + '">' + fn(r) + '</td>';
      });
      html += '</tr>';
    };
    var muted = '<span class="mo-muted">—</span>';

    row('연금기준액', function (r) { return r.valid ? comma(r.pensionBase) : muted; });
    row('원금대비 적립률', function (r) { return r.valid ? pct(r.accumRate, 1) : muted; });
    row('적용 지급률 (보너스)', function (r) {
      if (!r.valid) return '<div class="mo-cell-reason">' + esc(r.reason) + '</div>';
      return pct(r.effRate, 2) + (r.bonusPct ? ' <span class="mo-muted">(+' + r.bonusPct + '%)</span>' : '');
    });
    row('년 수령액', function (r) { return r.valid ? comma(r.annual) : '<span class="mo-none">가입조건 미충족</span>'; });
    row('월 수령액', function (r) { return r.valid ? '<b>' + comma(r.monthlyPay) + '원</b>' : muted; }, 'is-emphasis');
    row('총 납입금액', function (r) { return comma(r.principal); });
    row('원금회복 년수 / 나이', function (r) { return r.valid ? r.recoverYears + '년 (' + r.recoverAge + '세)' : '—'; });
    row('원금회복시점 누적수령액', function (r) { return r.valid ? comma(r.recoverTotal) : '—'; });
    row('사망보험금 기준액', function (r) { return r.valid ? comma(r.deathBase) : '—'; });
    row('원금회복 후 남은 사망보험금', function (r) { return r.valid ? comma(r.remainDeath) : '—'; });
    row('80세까지 누적수령액', function (r) { return r.valid ? comma(r.cum80) : '—'; });
    row('90세까지 누적수령액', function (r) { return r.valid ? comma(r.cum90) : '—'; });
    row('100세까지 누적수령액', function (r) { return r.valid ? comma(r.cum100) : '—'; });
    row('납입기간 체크', function (r) {
      return checkCell(r.condPayYears, (r.comp.allowedPayYears || []).join('·') + '년납만');
    });
    row('가입·개시연령 체크', function (r) {
      if (r.condAge) return '<span class="mo-yes">YES</span>';
      var msgs = [];
      if (!r.condStartAge) msgs.push('개시 ' + r.minStartAge + '~' + r.comp.maxStartAge + '세');
      if (!r.condEntryAge) msgs.push(r.maxEntryAge >= r.minEntryAge ? '가입 ' + r.minEntryAge + '~' + r.maxEntryAge + '세' : '가입불가');
      return '<span class="mo-no">' + esc(msgs.join(' / ')) + '</span>';
    });
    row('최소 유지기간 체크', function (r) { return checkCell(r.condPeriod, '최소' + r.comp.minTotalYears + '년'); });
    row('완납 후 최소거치 체크', function (r) { return checkCell(r.condDefer, '최소' + r.comp.minDeferYears + '년'); });
    row('최소 가입금액 체크', function (r) { return checkCell(r.condMinPay, '최저' + comma(r.requiredMinMonthly)); });
    row('사망보험금 기준', function (r) { return '<div class="mo-cell-text">' + esc(r.comp.deathBenefit) + '</div>'; });
    row('펀드 채권비율', function (r) { return '<div class="mo-cell-text">' + esc(r.comp.bondRatio) + '</div>'; });
    html += '</tbody>';
    tbl.innerHTML = html;
  }

  /* ---------- KDB 연금선지급 비교 ---------- */
  function renderAdv(c) {
    var box = $('#moAdvRate');
    if (box && !box.dataset.ready) {
      box.innerHTML = (ADVC.rates || [10, 20, 30, 40]).map(function (v) {
        return '<button type="button" class="seg-btn' + (v === state.advRate ? ' is-on' : '') +
          '" data-adv="' + v + '">' + v + '%</button>';
      }).join('');
      box.dataset.ready = '1';
      box.addEventListener('click', function (e) {
        var b = e.target.closest('[data-adv]');
        if (!b) return;
        state.advRate = Number(b.dataset.adv);
        $$('#moAdvRate .seg-btn').forEach(function (x) { x.classList.toggle('is-on', Number(x.dataset.adv) === state.advRate); });
        saveInput();
        renderAll();
      });
    }
    $$('#moAdvRate .seg-btn').forEach(function (x) {
      x.classList.toggle('is-on', Number(x.dataset.adv) === state.advRate);
    });

    var advPct = Math.max(10, Math.min(40, Math.round(state.advRate / 10) * 10));
    var varPct = Math.min(ADVC.varCap || 30, advPct);
    var kdbVar = c.results.filter(function (r) { return r.comp.id === 'kdb'; })[0];
    var kdbNon = c.results.filter(function (r) { return r.comp.id === 'kdb_nonvar'; })[0];

    $('#moAdvMeta').textContent = (state.name || '고객') + ' (' + c.useAge + '세·' + state.gender + ') | 월 ' +
      comma(state.monthly) + '원·' + state.payYears + '년납 | ' + state.startAge + '세 개시 | 선지급률 ' + advPct + '%';

    var tbl = $('#moAdvTable');
    var splitBox = $('#moAdvSplit');

    if (!kdbVar || !kdbNon || (!kdbVar.valid && !kdbNon.valid)) {
      var msg = [kdbVar && !kdbVar.valid ? 'KDB 변액: ' + kdbVar.reason : '',
                 kdbNon && !kdbNon.valid ? 'KDB 비변액: ' + kdbNon.reason : ''].filter(Boolean).join(' / ');
      tbl.innerHTML = '<tbody><tr><td class="mo-cell-reason" style="text-align:center;">가입조건 미충족으로 선지급 비교를 표시할 수 없습니다. (' + esc(msg) + ')</td></tr></tbody>';
      splitBox.innerHTML = '';
      return;
    }

    var makeAdv = function (r, ratioPct) {
      var ratio = ratioPct / 100;
      var lump = ratio > 0 ? r.pensionBase * ratio : 0;
      var ann = r.annual * (1 - ratio);
      var mon = r.monthlyPay * (1 - ratio);
      var remPrincipal = Math.max(0, r.principal - lump);
      var recY = ann > 0 ? Math.ceil(remPrincipal / ann) : 0;
      var recTotal = lump + ann * recY;
      var c80 = state.startAge <= 80 ? lump + ann * (80 - state.startAge + 1) : lump;
      var c90 = state.startAge <= 90 ? lump + ann * (90 - state.startAge + 1) : lump;
      var c100 = state.startAge <= 100 ? lump + ann * (100 - state.startAge + 1) : lump;
      return { principal: r.principal, base: r.pensionBase, lump: lump, ann: ann, mon: mon,
               recY: recY, recTotal: recTotal, c80: c80, c90: c90, c100: c100 };
    };

    var cols = [];
    if (kdbVar.valid) {
      cols.push({ title: 'KDB 변액 (기본)', badge: '<span class="mo-badge is-blue">변액</span>', d: makeAdv(kdbVar, 0) });
      cols.push({ title: 'KDB 변액 (' + (advPct > (ADVC.varCap || 30) ? '최대 ' + (ADVC.varCap || 30) + '%' : varPct + '%') + ' 선지급)',
                  badge: '<span class="mo-badge is-blue">변액</span>', d: makeAdv(kdbVar, varPct) });
    }
    if (kdbNon.valid) {
      cols.push({ title: 'KDB 비변액 (기본)', badge: '<span class="mo-badge is-teal">비변액</span>', d: makeAdv(kdbNon, 0) });
      cols.push({ title: 'KDB 비변액 (' + advPct + '% 선지급)', badge: '<span class="mo-badge is-teal">비변액</span>', d: makeAdv(kdbNon, advPct) });
    }

    var html = '<thead><tr><th class="mo-rowhead">구분 (' + state.startAge + '세 개시)</th>';
    cols.forEach(function (col) { html += '<th>' + col.title + '<div class="mo-th-type">' + col.badge + '</div></th>'; });
    html += '</tr></thead><tbody>';
    var arow = function (t, fn, cls) {
      html += '<tr' + (cls ? ' class="' + cls + '"' : '') + '><th class="mo-rowhead">' + t + '</th>';
      cols.forEach(function (col) { html += '<td>' + fn(col.d) + '</td>'; });
      html += '</tr>';
    };
    arow('납입금액', function (d) { return comma(d.principal) + '원'; });
    arow('연금기준액', function (d) { return comma(d.base) + '원'; });
    arow('선지급 금액 (일시금 기준)', function (d) {
      return d.lump > 0 ? '<span class="mo-lump">' + comma(d.lump) + '원</span>' : '<span class="mo-muted">0원</span>';
    });
    arow('년 수령액 (기본)', function (d) { return comma(d.ann); });
    arow('월 수령액 (기본)', function (d) { return '<b>' + comma(d.mon) + '원</b>'; }, 'is-emphasis');
    arow('80세까지 누적수령액', function (d) { return comma(d.c80); });
    arow('90세까지 누적수령액', function (d) { return comma(d.c90); });
    arow('100세까지 누적수령액', function (d) { return comma(d.c100); });
    html += '</tbody>';
    tbl.innerHTML = html;

    var buildSplit = function (dAdv, label) {
      var factor = ADVC.splitFactor || 1.010189;
      var out = '<div class="mo-split-block"><div class="mo-split-title">▶ ' + label + '</div>';
      out += '<table class="mo-table mo-table--mini"><thead><tr><th>구분</th><th>기본지급액</th><th>추가지급액</th><th>합계지급액</th></tr></thead><tbody>';
      (ADVC.splits || []).forEach(function (s) {
        var addAnn = (dAdv.lump * s.ratio) / s.years;
        var addMon = (addAnn / 12) * factor;
        out += '<tr><th class="mo-rowhead">' + s.years + '년 분할 · 년 지급액</th><td>' + comma(dAdv.ann) + '</td><td>' + comma(addAnn) +
               '</td><td><b>' + comma(dAdv.ann + addAnn) + '</b></td></tr>';
        out += '<tr class="is-emphasis"><th class="mo-rowhead">' + s.years + '년 분할 · 월 지급액</th><td>' + comma(dAdv.mon) + '</td><td>' + comma(addMon) +
               '</td><td><b>' + comma(dAdv.mon + addMon) + '원</b></td></tr>';
      });
      out += '</tbody></table></div>';
      return out;
    };

    var capNote = (kdbVar.valid && advPct > (ADVC.varCap || 30))
      ? '<div class="mo-note">※ 더!행복드림변액연금보험2601은 선지급 최대 30%(10% 단위)까지 가능하여 <b>30% 기준</b>으로 계산되었습니다.</div>' : '';
    splitBox.innerHTML =
      (kdbVar.valid ? capNote + buildSplit(makeAdv(kdbVar, varPct), 'KDB 변액 — 선지급 후 분할지급') : '') +
      (kdbNon.valid ? buildSplit(makeAdv(kdbNon, advPct), 'KDB 비변액 — 선지급 후 분할지급') : '');
  }

  /* ---------- 비교안내장 ---------- */
  function renderSheet(c) {
    var checks = $('#moChecks');
    if (checks && !checks.dataset.ready) {
      checks.innerHTML = companies.map(function (co) {
        return '<label class="mo-check"><input type="checkbox" value="' + co.id + '"' +
          (state.picks.indexOf(co.id) >= 0 ? ' checked' : '') + '> ' + esc(co.name) + '</label>';
      }).join('');
      checks.dataset.ready = '1';
      checks.addEventListener('change', function (e) {
        var id = e.target.value;
        if (e.target.checked) { if (state.picks.indexOf(id) < 0) state.picks.push(id); }
        else state.picks = state.picks.filter(function (x) { return x !== id; });
        saveInput();
        renderSheet(c);
      });
    }

    $('#moSheetDate').textContent = ymd(c.ref);
    $('#moSheetName').textContent = state.name || '—';
    $('#moSheetDob').textContent = (state.dob || '—') + (c.age == null ? '' : ' (보험나이 ' + c.age + '세)');
    $('#moSheetGender').textContent = state.gender;
    $('#moSheetPay').textContent = '월 ' + comma(state.monthly) + '원 / ' + state.payYears + '년납';
    $('#moSheetStart').textContent = state.startAge + '세 개시 / 총 ' + comma(c.principal) + '원';

    var picked = c.results.filter(function (r) { return state.picks.indexOf(r.comp.id) >= 0; });
    $('#moSheetProducts').innerHTML = picked.map(function (r) {
      return '<tr><th class="mo-rowhead">' + esc(r.comp.name) + ' ' +
        (r.comp.productType === '비변액' ? '<span class="mo-badge is-teal">비변액</span>' : '<span class="mo-badge is-blue">변액</span>') +
        '</th><td>' + esc(r.comp.productName) + '</td></tr>';
    }).join('') || '<tr><td colspan="2" class="mo-muted">안내장에 넣을 보험사를 1개 이상 선택하세요.</td></tr>';

    var tbl = $('#moSheetTable');
    if (!picked.length) {
      tbl.innerHTML = '<tbody><tr><td class="mo-muted" style="text-align:center;">비교할 보험사를 1개 이상 선택해 주세요.</td></tr></tbody>';
      return;
    }
    var html = '<thead><tr><th class="mo-rowhead">구분 (' + state.startAge + '세 개시)</th>';
    picked.forEach(function (r) {
      html += '<th>' + esc(r.comp.name) + '<div class="mo-th-type">' +
        (r.comp.productType === '비변액' ? '<span class="mo-badge is-teal">비변액</span>' : '<span class="mo-badge is-blue">변액</span>') +
        '</div></th>';
    });
    html += '</tr></thead><tbody>';
    var row = function (t, fn, cls) {
      html += '<tr' + (cls ? ' class="' + cls + '"' : '') + '><th class="mo-rowhead">' + t + '</th>';
      picked.forEach(function (r) { html += '<td>' + fn(r) + '</td>'; });
      html += '</tr>';
    };
    row('연금기준액', function (r) { return r.valid ? comma(r.pensionBase) + '원' : '—'; });
    row('원금대비 적립률', function (r) { return r.valid ? pct(r.accumRate, 1) : '—'; });
    row('년 수령액', function (r) { return r.valid ? comma(r.annual) + '원' : '<span class="mo-none">가입조건 미충족 (' + esc(r.reason) + ')</span>'; });
    row('월 수령액', function (r) { return r.valid ? '<b>' + comma(r.monthlyPay) + '원</b>' : '—'; }, 'is-emphasis');
    row('원금회복 년수 / 나이', function (r) { return r.valid ? r.recoverYears + '년 (' + r.recoverAge + '세)' : '—'; });
    row('원금회복시점 누적수령액', function (r) { return r.valid ? comma(r.recoverTotal) + '원' : '—'; });
    row('사망보험금 기준액', function (r) { return r.valid ? comma(r.deathBase) + '원' : '—'; });
    row('원금회복 후 남은 사망보험금', function (r) { return r.valid ? comma(r.remainDeath) + '원' : '—'; });
    row('80세까지 누적수령액', function (r) { return r.valid ? comma(r.cum80) + '원' : '—'; });
    row('90세까지 누적수령액', function (r) { return r.valid ? comma(r.cum90) + '원' : '—'; });
    row('100세까지 누적수령액', function (r) { return r.valid ? comma(r.cum100) + '원' : '—'; });
    row('납입기간', function (r) { return checkCell(r.condPayYears, (r.comp.allowedPayYears || []).join('·') + '년납만'); });
    row('가입·개시연령', function (r) {
      if (r.condAge) return '<span class="mo-yes">YES</span>';
      return '<span class="mo-no">' + (r.condStartAge ? '' : '개시 ' + r.minStartAge + '~' + r.comp.maxStartAge + '세 ') +
        (r.condEntryAge ? '' : '가입 ' + (r.maxEntryAge >= r.minEntryAge ? r.minEntryAge + '~' + r.maxEntryAge + '세' : '불가')) + '</span>';
    });
    row('최소 유지 / 거치', function (r) {
      return checkCell(r.condPeriod && r.condDefer,
        (!r.condPeriod ? '최소' + r.comp.minTotalYears + '년 ' : '') + (!r.condDefer ? '거치최소' + r.comp.minDeferYears + '년' : ''));
    });
    row('최소 가입금액', function (r) { return checkCell(r.condMinPay, '최저' + comma(r.requiredMinMonthly)); });
    row('사망보험금 기준', function (r) { return '<div class="mo-cell-text">' + esc(r.comp.deathBenefit) + '</div>'; });
    html += '</tbody>';
    tbl.innerHTML = html;
  }

  /* ---------- 보험사 요율표 설정 ---------- */
  function renderEditor() {
    var box = $('#moEditor');
    box.innerHTML = companies.map(function (co, ci) {
      var numIn = function (field, val, step, w) {
        return '<input class="mo-raw" data-ci="' + ci + '" data-field="' + field + '" type="number" step="' + step +
          '" value="' + val + '" style="width:' + w + 'px">';
      };
      var rates = co.rates.map(function (rt, ri) {
        return '<tr>' +
          '<td class="mo-num">' + rt.minAge + '~' + rt.maxAge + '세</td>' +
          '<td class="mo-num"><input class="mo-raw" data-ci="' + ci + '" data-rate="' + ri + '" data-field="male" type="number" step="0.01" value="' + rt.male + '"></td>' +
          '<td class="mo-num"><input class="mo-raw" data-ci="' + ci + '" data-rate="' + ri + '" data-field="female" type="number" step="0.01" value="' + rt.female + '"></td>' +
          '<td class="mo-num"><input class="mo-raw" data-ci="' + ci + '" data-rate="' + ri + '" data-field="minAge" type="number" value="' + rt.minAge + '"></td>' +
          '<td class="mo-num"><input class="mo-raw" data-ci="' + ci + '" data-rate="' + ri + '" data-field="maxAge" type="number" value="' + rt.maxAge + '"></td>' +
          '</tr>';
      }).join('');
      var bonuses = co.bonuses.map(function (bn, bi) {
        return '<tr>' +
          '<td class="mo-num"><input class="mo-raw" data-ci="' + ci + '" data-bonus="' + bi + '" data-field="minY" type="number" value="' + bn.minY + '"></td>' +
          '<td class="mo-num"><input class="mo-raw" data-ci="' + ci + '" data-bonus="' + bi + '" data-field="maxY" type="number" value="' + bn.maxY + '"></td>' +
          '<td class="mo-num"><input class="mo-raw" data-ci="' + ci + '" data-bonus="' + bi + '" data-field="pct" type="number" step="0.1" value="' + bn.pct + '"></td>' +
          '</tr>';
      }).join('');
      return '' +
        '<div class="mo-rate-card" data-ci="' + ci + '">' +
          '<div class="mo-rate-head">' +
            '<strong>' + esc(co.name) + ' ' +
              (co.productType === '비변액' ? '<span class="mo-badge is-teal">비변액</span>' : '<span class="mo-badge is-blue">변액</span>') +
              ' — ' + esc(co.productName) + '</strong>' +
            '<button type="button" class="btn-mini" data-reset="' + ci + '">이 회사 초기화</button>' +
          '</div>' +
          '<div class="mo-rate-fields">' +
            '<label>제1금리(%) ' + numIn('r1', co.r1, 0.1, 62) + '</label>' +
            '<label>제2금리(%) ' + numIn('r2', co.r2, 0.1, 62) + '</label>' +
            '<label>1차 적용한도(년) ' + numIn('r1Limit', co.r1Limit != null ? co.r1Limit : 20, 1, 56) + '</label>' +
            '<label>월환산계수 ' + numIn('monthlyFactor', co.monthlyFactor, 0.000001, 92) + '</label>' +
            '<label>최대개시(세) ' + numIn('maxStartAge', co.maxStartAge, 1, 56) + '</label>' +
            '<label>최소유지(년) ' + numIn('minTotalYears', co.minTotalYears, 1, 56) + '</label>' +
            '<label>최소거치(년) ' + numIn('minDeferYears', co.minDeferYears, 1, 56) + '</label>' +
            '<label>최저월납(원) ' + numIn('minMonthly', co.minMonthly, 10000, 86) + '</label>' +
            '<label>가능납기(년) <input class="mo-raw" data-ci="' + ci + '" data-field="allowedPayYears" type="text" value="' +
              (co.allowedPayYears || []).join(',') + '" style="width:118px"></label>' +
          '</div>' +
          '<div class="mo-rate-grid">' +
            '<table class="mo-table mo-table--mini"><thead><tr><th>개시연령</th><th>남 지급률</th><th>여 지급률</th><th>시작</th><th>끝</th></tr></thead><tbody>' + rates + '</tbody></table>' +
            '<table class="mo-table mo-table--mini"><thead><tr><th>보너스 시작</th><th>끝</th><th>가산(%)</th></tr></thead><tbody>' + bonuses + '</tbody></table>' +
          '</div>' +
        '</div>';
    }).join('');
  }

  function bindEditor() {
    var box = $('#moEditor');
    if (box.dataset.bound) return;
    box.dataset.bound = '1';
    box.addEventListener('change', function (e) {
      var el = e.target;
      if (!el.classList.contains('mo-raw')) return;
      var ci = Number(el.dataset.ci);
      var co = companies[ci];
      if (!co) return;
      var v = el.value;
      if (el.dataset.rate != null) {
        co.rates[Number(el.dataset.rate)][el.dataset.field] = Number(v);
      } else if (el.dataset.bonus != null) {
        co.bonuses[Number(el.dataset.bonus)][el.dataset.field] = Number(v);
      } else if (el.dataset.field === 'allowedPayYears') {
        co.allowedPayYears = String(v).split(',').map(function (x) { return Math.round(parseNum(x)); }).filter(function (x) { return x > 0; });
      } else {
        co[el.dataset.field] = Number(v);
      }
      $('#moRatesDirty').hidden = false;
      renderAll();
    });
    box.addEventListener('click', function (e) {
      var b = e.target.closest('[data-reset]');
      if (!b) return;
      var ci = Number(b.dataset.reset);
      companies[ci] = clone(BASE[ci]);
      renderEditor();
      renderAll();
      toast(BASE[ci].name + ' 요율을 초기값으로 되돌렸습니다 (저장 전)');
    });
  }

  function bindActions() {
    var saveBtn = $('#moRatesSave');
    if (saveBtn) saveBtn.addEventListener('click', function () {
      if (saveRates()) {
        $('#moRatesDirty').hidden = true;
        toast('보험사 요율표를 이 브라우저에 저장했습니다');
      } else {
        toast('브라우저 저장에 실패했습니다');
      }
    });
    var resetBtn = $('#moRatesReset');
    if (resetBtn) resetBtn.addEventListener('click', function () {
      companies = clone(BASE);
      try { localStorage.removeItem(RATES_STORE); } catch (e) { /* noop */ }
      renderEditor();
      renderAll();
      $('#moRatesDirty').hidden = true;
      toast('요율표를 원본 데이터로 되돌렸습니다');
    });
    var expBtn = $('#moRatesExport');
    if (expBtn) expBtn.addEventListener('click', function () {
      var blob = new Blob([JSON.stringify({ meta: META, companies: companies }, null, 2)], { type: 'application/json' });
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'monthly-rates-' + ymd(new Date()) + '.json';
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    });
    var printBtn = $('#moPrint');
    if (printBtn) printBtn.addEventListener('click', function () { window.print(); });

    var top = $('#moTop3');
    if (top) top.addEventListener('click', function (e) {
      var b = e.target.closest('[data-add]');
      if (!b) return;
      addToCompare(b.dataset.add);
    });
  }

  /* 탭 ① 비교표에 담기 */
  /* 지금 입력(월 납입·납입년수·개시나이·보험나이) 그대로 비교표에 넣을 상품을 만든다. */
  function comparePayload(id) {
    var c = compute();
    var r = c.results.filter(function (x) { return x.comp.id === id; })[0];
    if (!r || !r.valid) {
      return { error: (r ? r.comp.name : '상품') + ' 가입조건을 충족하지 않아 담을 수 없습니다'
        + (r && r.reason ? ' (' + r.reason + ')' : '') };
    }
    var payYears = state.payYears;
    return {
      plan: {
        sourceKey: 'monthly:' + id,
        name: r.comp.name + ' ' + r.comp.productName + ' · ' + payYears + '년납',
        type: r.comp.productType === '변액' ? '국내 변액연금(적립형)' : '국내 비변액연금(적립형)',
        currency: 'KRW',
        monthly: state.monthly,
        payYears: payYears,
        startAge: state.startAge,
        payoutType: '종신',
        payoutMonthly: r.monthlyPay,
        /* 개시시점 적립금(연금기준액)을 환급률로 환산해 넣는다 — 5·10·15·20년 중도해지 값은 요율표에 없다(0 = '—') */
        rates: { y5: 0, y10: 0, y15: 0, y20: 0, start: r.accumRate },
        tags: [r.comp.productType, payYears + '년납', '적립률 ' + pct(r.accumRate, 1)],
        caution: '요율표 기준 상담용 추정치 · 연금기준액 ' + comma(r.pensionBase) + '원(원금대비 '
          + pct(r.accumRate, 1) + ') · 5·10·15·20년 중도해지 환급률은 요율표에 없어 비워 둡니다'
          + ' · 실제 가입금액은 보험사 설계 프로그램으로 확인',
        color: r.comp.productType === '변액' ? '#2f5b96' : '#2e7d6f'
      }
    };
  }

  function addToCompare(id) {
    if (!window.__pensionApp || !window.__pensionApp.addPlan) return;
    var built = comparePayload(id);
    if (!built || built.error) { toast(built && built.error ? built.error : '지금 조건에서는 담을 수 없습니다'); return; }
    var r = compute().results.filter(function (x) { return x.comp.id === id; })[0];
    if (!r) return;
    var out = window.__pensionApp.addPlan(built.plan);
    if (out && out.mode === 'updated') toast(r.comp.name + ' 조건을 비교표에서 갱신했습니다');
    else if (out && out.included) toast(r.comp.name + '을(를) 탭 ① 비교표에 담았습니다 (' + out.count + '/4)');
    else toast('비교표가 4개로 가득 찼습니다 · 탭 ①에서 자리를 비우면 담깁니다');
  }

  /* 탭 ① 상단 [다른 탭 상품 바로 담기] — 지금 입력 조건에서 가입 가능한 9종 */
  function quickOptions() {
    var c = compute();
    return c.results.map(function (r) {
      return {
        label: r.comp.name,
        note: state.payYears + '년납',
        off: !r.valid,
        offReason: r.reason,
        title: r.comp.name + ' ' + r.comp.productName + ' · ' + state.payYears + '년납 · '
          + state.startAge + '세 개시' + (r.valid ? '' : ' · ' + r.reason),
        key: function () { return 'monthly:' + r.comp.id; },
        payload: function () { return comparePayload(r.comp.id); }
      };
    });
  }

  /* ---------- 입력 바인딩 ---------- */
  function syncInputs() {
    $('#moName').value = state.name || '';
    $('#moDob').value = state.dob || '';
    $('#moMonthly').value = comma(state.monthly);
    $('#moPay').value = String(state.payYears);
    $('#moStart').value = String(state.startAge);
    $$('#moGender .seg-btn').forEach(function (b) {
      b.classList.toggle('is-on', b.dataset.gender === state.gender);
    });
  }

  function bindInputs() {
    var recalc = function () { saveInput(); renderAll(); };
    $('#moName').addEventListener('input', function () {
      state.name = $('#moName').value;
      recalc();
      if (window.APP_CUSTOMER && window.APP_CUSTOMER.update) window.APP_CUSTOMER.update({ name: state.name }, 'monthly');
    });
    $('#moDob').addEventListener('change', function () {
      state.dob = $('#moDob').value;
      recalc();
      if (window.APP_CUSTOMER && window.APP_CUSTOMER.update) {
        var age = window.APP_CUSTOMER.ageFromBirth ? window.APP_CUSTOMER.ageFromBirth(state.dob) : null;
        window.APP_CUSTOMER.update({ birth: state.dob, age: age == null ? '' : age }, 'monthly');
      }
    });
    $('#moMonthly').addEventListener('input', function (e) {
      var raw = e.target.value.replace(/[^0-9]/g, '');
      var pos = e.target.value.length;
      e.target.value = raw ? Number(raw).toLocaleString('ko-KR') : '';
      state.monthly = Number(raw) || 0;
      if (pos !== e.target.value.length) { /* 커서 위치는 브라우저에 맡긴다 */ }
      recalc();
    });
    $('#moPay').addEventListener('change', function () {
      state.payYears = Math.max(1, Math.round(parseNum($('#moPay').value)));
      $('#moPay').value = String(state.payYears);
      recalc();
    });
    $('#moStart').addEventListener('change', function () {
      state.startAge = Math.max(1, Math.round(parseNum($('#moStart').value)));
      $('#moStart').value = String(state.startAge);
      recalc();
      if (window.APP_CUSTOMER && window.APP_CUSTOMER.update) window.APP_CUSTOMER.update({ retireAge: state.startAge }, 'monthly');
    });
    $('#moGender').addEventListener('click', function (e) {
      var b = e.target.closest('[data-gender]');
      if (!b) return;
      state.gender = b.dataset.gender;
      $$('#moGender .seg-btn').forEach(function (x) { x.classList.toggle('is-on', x === b); });
      recalc();
    });

    var quickMonthly = [500000, 1000000, 1500000, 2000000];
    $('#moQuickMonthly').innerHTML = quickMonthly.map(function (v) {
      return '<button type="button" class="mo-quick" data-monthly="' + v + '">' + (v / 10000) + '만</button>';
    }).join('');
    $('#moQuickMonthly').addEventListener('click', function (e) {
      var b = e.target.closest('[data-monthly]');
      if (!b) return;
      state.monthly = Number(b.dataset.monthly);
      $('#moMonthly').value = comma(state.monthly);
      recalc();
    });

    $('#moQuickPay').innerHTML = [5, 7, 10, 12, 15, 20].map(function (v) {
      return '<button type="button" class="mo-quick" data-pay="' + v + '">' + v + '년</button>';
    }).join('');
    $('#moQuickPay').addEventListener('click', function (e) {
      var b = e.target.closest('[data-pay]');
      if (!b) return;
      state.payYears = Number(b.dataset.pay);
      $('#moPay').value = String(state.payYears);
      recalc();
    });

    $('#moQuickStart').innerHTML = [55, 60, 65, 70, 80].map(function (v) {
      return '<button type="button" class="mo-quick" data-start="' + v + '">' + v + '세</button>';
    }).join('');
    $('#moQuickStart').addEventListener('click', function (e) {
      var b = e.target.closest('[data-start]');
      if (!b) return;
      state.startAge = Number(b.dataset.start);
      $('#moStart').value = String(state.startAge);
      recalc();
      if (window.APP_CUSTOMER && window.APP_CUSTOMER.update) window.APP_CUSTOMER.update({ retireAge: state.startAge }, 'monthly');
    });
  }

  /* ---------- 고지 문구 (요율표 기준, 정적) ---------- */
  function renderNotes() {
    var setTxt = function (sel, text) { var el = $(sel); if (el) el.textContent = text || ''; };
    setTxt('#moTopNotice', META.notice || '');
    var noteEl = $('#moNoteFootnote');
    if (noteEl) {
      noteEl.innerHTML = (META.productNote || []).map(function (t) { return '※ ' + esc(t); }).join('<br>') +
        '<br>' + esc(META.footnote || '');
    }
    setTxt('#moFootFootnote', (META.notice ? META.notice + ' ' : '') + (META.footnote || ''));

    var death = $('#moSheetDeathNote');
    if (death) {
      death.innerHTML = '<b>※ 사망보험금 기준:</b><br>' + (META.deathNote || []).map(function (t) {
        return '· ' + esc(t);
      }).join('<br>');
    }
    var prod = $('#moSheetProductNote');
    if (prod) {
      prod.innerHTML = (META.productNote || []).map(function (t) { return '※ ' + esc(t); }).join('<br>');
    }
    setTxt('#moSheetFoot', (META.notice || '') + ' ' + (META.footnote || ''));
  }

  /* ---------- 전체 렌더 ---------- */
  var last;
  function renderAll() {
    var c = compute();
    last = c;
    renderLinkNote();
    renderSummary(c);
    renderTop(c);
    renderBars(c);
    renderTable(c);
    renderAdv(c);
    renderSheet(c);
    if (window.PENSION_COMPARE_SOURCES) window.PENSION_COMPARE_SOURCES.changed('monthly');
  }

  function init() {
    if (!$('#tab-monthly')) return;
    syncInputs();
    bindInputs();
    bindActions();
    bindEditor();
    if (window.APP_CUSTOMER && window.APP_CUSTOMER.get) {
      applyCustomer({ origin: 'init', customer: window.APP_CUSTOMER.get() });
    }
    renderNotes();
    renderEditor();
    renderAll();
    if (window.APP_CUSTOMER && window.APP_CUSTOMER.on) {
      window.APP_CUSTOMER.on(function (d) {
        if (!d || d.origin === 'monthly') return;
        applyCustomer(d);
      });
    }
    window.__monthlyTab = {
      refresh: function () { syncInputs(); renderAll(); },
      state: function () { return clone(state); },
      results: function () {
        var c = compute();
        return c.results.map(function (r) {
          return { id: r.comp.id, name: r.comp.name, valid: r.valid, reason: r.reason,
                   pensionBase: r.pensionBase, annual: r.annual, monthlyPay: r.monthlyPay,
                   accumRate: r.accumRate, effRate: r.effRate, bonusPct: r.bonusPct,
                   recoverYears: r.recoverYears, deathBase: r.deathBase };
        });
      },
      summary: function () {
        var c = compute();
        return { age: c.age, totalYears: c.totalYears, deferYears: c.deferYears,
                 d1: c.d1, d2: c.d2, principal: c.principal, topId: c.topId,
                 startDate: ymd(c.startDate), best: c.best };
      },
      companies: function () { return clone(companies); },
      setState: function (patch) { Object.assign(state, patch || {}); syncInputs(); renderAll(); },
      addToCompare: addToCompare,
      age: insuranceAge
    };
    if (window.PENSION_COMPARE_SOURCES) {
      window.PENSION_COMPARE_SOURCES.register({ tabKey: 'monthly', label: '탭 ⑥ 매월 적립형', options: quickOptions });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
