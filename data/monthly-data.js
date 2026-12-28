/* 든든파트너스 · 탭 6 「국내 매월 적립형 연금」 데이터
 *
 * 적립형(월납) 변액·비변액 연금 9종의 요율 원본.
 *   · 확정금리 1차/2차(r1·r2·r1Limit)와 월 환산계수(monthlyFactor)
 *   · 연금개시 연령구간별 지급률(남/여)과 장기유지보너스 구간
 *   · 가입·개시 조건(최소유지기간·최소거치·최저월납·가능납기·가입나이 규칙)
 *
 * 각 보험사 요율 원본 시트(보험사RawData)와 대조해 탭 안 [보험사 요율표 설정]에서
 * 값을 고치고 브라우저에 저장할 수 있다. 화면 구성은 2026-11 기준 공개된
 * 적립형 연금 비교 계산기(wealthvisor-pension.netlify.app)를 그대로 옮겼다.
 */
window.MONTHLY_DATA = {
  meta: {
    brand: '든든파트너스',
    brandSub: '전경일 대표 · 연금·자산 통합 비교',
    kakao: 'https://pf.kakao.com/_QZdWX',
    basis: '2026년 11월 기준 · 보험사 요율표 대조',
    notice: '※ 이 자료는 2026년 11월 기준이며, 월 수령액은 회사별 공시이율에 따라 변동될 수 있습니다. 연 수령액을 기준으로 확인하시고, 월 수령액은 참고용으로만 활용해 주시기 바랍니다.',
    deposit: '상품 예금자보호법 적용대상 여부를 꼭 확인하세요. (2016년 6월 이후 변액보험 상품 중에서도 최저보증(연금기준액 보증 등) 부분은 예금자보호 대상에 적용됩니다.)',
    deathNote: [
      'KDB(변액·비변액) / IBK: 연금기준액 (연금개시 후 기수령 연금액 차감)',
      'IM트래블PRO: 사망 당시 계약자적립액과 최저사망적립액(이미 납입한 보험료의 150%와 평생연금기준금액 중 큰 금액, 개시 후 기수령 연금액 차감) 중 큰 금액 지급 (지급 후 계약 소멸)',
      'IM마스터PRO: 사망 당시 계약자적립액과 최저사망적립액(이미 납입한 보험료×150%, 연금개시 후 기수령 평생연금 합계 차감) 중 큰 금액 지급 (지급 후 계약 소멸)',
      '신한 ONE더라이프2607: 연금개시 전·후 보험기간 중 피보험자 사망 시 「사망 당시의 계약자적립액과 최저사망지급금 중 큰 금액」 지급 (지급 후 계약 소멸)',
      'iM 세이프PRO2601: 최저사망적립액 기준 — 만 15세 미만 가입 시 기납입보험료, 만 15세 이상 가입 시 연금기준금액 (연금개시 후 기수령 100세연금 합계 차감, 0 미만 시 0)',
      'KB 100세든든연금보험2609: 납입보험료 기준'
    ],
    productNote: [
      'KDB 연금선지급: 더!행복드림변액연금보험2601은 10~30% (10% 단위), KDB더! 행복플러스UP연금보험(보증형)2611은 10~40% (10% 단위)로 선택 이용할 수 있습니다.',
      'KDB더! 행복플러스UP연금보험(보증형)2611: 선택 가능한 상품구성으로 금액보증연금에 케어증액연금 지급 (케어형 가입, 중증치매상태 진단 또는 1~2등급 장기요양상태 판정 시 연금액의 50% 추가 지급).',
      '연금 수령 중 연금기준액(최저사망적립액)이 소진되어도 생존 시 정해진 기간(변액 종신 / 비변액 100세) 동안 연금은 계속 지급됩니다.',
      'IM트래블PRO 5·7년납 / 연금개시 66~85세 / 가입나이 51~(개시나이-15)세 / 보험기간(개시 전: 계약일~개시나이 계약해당일 전일, 개시 후: 개시나이 계약해당일~종신) · IM스타트PRO 최저사망적립액은 기납입보험료 기준 · 신한라이프 최저 월보험료 30만원(100세 보증형) · KDB비변액 최저 월보험료 10만원.',
      '각 보험사별 세부 요율(연령대별 지급률·장기유지보너스·확정금리)은 아래 [보험사 요율표 설정]에서 원본 시트(보험사RawData)와 대조하여 언제든 수정·저장할 수 있습니다.'
    ],
    adv: {
      rates: [10, 20, 30, 40],
      varCap: 30,
      splitFactor: 1.010189,
      splits: [
        { years: 10, ratio: 1.09, label: '10년 선지급형 (109% 분할지급)' },
        { years: 5, ratio: 1.05, label: '5년 선지급형 (105% 분할지급)' }
      ]
    },
    footnote: '계산은 보험사 요율표(확정금리 1·2차 단리 + 연령구간 지급률 + 장기유지보너스)로 산출한 상담용 추정치입니다. 실제 가입 금액은 각 보험사 설계 프로그램으로 확정해야 하며, 변액상품은 운용실적에 따라 달라집니다.'
  },
  companies: [
  {
    id: 'kdb',
    productType: '변액',
    name: 'KDB',
    productName: '더!행복드림변액연금보험2601',
    r1: 7.0, r2: 6.0, r1Limit: 20,
    monthlyFactor: 1.009068,
    advDeclaredRate: 2.0,
    advMonthlyFactor: 1.010189,
    maxStartAge: 80,
    minMonthly: 100000,
    minTotalYears: 20,
    minDeferYears: 5,
    allowedPayYears: [5, 7, 10, 12, 15, 20],
    is85Allowed: false,
    deathBaseType: 'base',
    deathBenefit: '연금기준액 (연금개시 후 기수령 연금액 차감)',
    bondRatio: '채권비율 50% 이상',
    rates: [
      { minAge: 55, maxAge: 59, male: 4.28, female: 4.06 },
      { minAge: 60, maxAge: 64, male: 4.97, female: 4.76 },
      { minAge: 65, maxAge: 69, male: 5.45, female: 5.18 },
      { minAge: 70, maxAge: 74, male: 5.88, female: 5.67 },
      { minAge: 75, maxAge: 80, male: 5.88, female: 5.67 }
    ],
    bonuses: [
      { minY: 0,  maxY: 24, pct: 0 },
      { minY: 25, maxY: 29, pct: 10 },
      { minY: 30, maxY: 39, pct: 15 },
      { minY: 40, maxY: 99, pct: 25 }
    ]
  },
  {
    id: 'ibk',
    productType: '변액',
    name: 'IBK',
    productName: 'IBK 연금액 평생보증받는 변액연금보험2611',
    r1: 8.0, r2: 5.0, r1Limit: 20,
    monthlyFactor: 1.011536,
    maxStartAge: 80,
    minMonthly: 100000,
    minTotalYears: 12,
    minDeferYears: 5,
    allowedPayYears: [5, 7, 10, 12, 15, 20],
    is85Allowed: false,
    deathBaseType: 'base',
    deathBenefit: '연금기준액 (연금개시 후 기수령 연금액 차감)',
    bondRatio: '채권비율 50% 이상',
    rates: [
      { minAge: 30, maxAge: 39, male: 2.40, female: 2.20 },
      { minAge: 40, maxAge: 49, male: 2.80, female: 2.60 },
      { minAge: 50, maxAge: 54, male: 3.05, female: 2.85 },
      { minAge: 55, maxAge: 59, male: 3.50, female: 3.30 },
      { minAge: 60, maxAge: 64, male: 4.30, female: 4.12 },
      { minAge: 65, maxAge: 69, male: 5.12, female: 4.89 },
      { minAge: 70, maxAge: 79, male: 5.60, female: 5.42 },
      { minAge: 80, maxAge: 80, male: 5.60, female: 5.42 }
    ],
    bonuses: [
      { minY: 0,  maxY: 19, pct: 0 },
      { minY: 20, maxY: 24, pct: 20.2 },
      { minY: 25, maxY: 29, pct: 25.2 },
      { minY: 30, maxY: 34, pct: 30.2 },
      { minY: 35, maxY: 39, pct: 32.2 },
      { minY: 40, maxY: 99, pct: 42.2 }
    ]
  },
  {
    id: 'im_master',
    productType: '변액',
    name: 'IM마스터PRO',
    productName: 'iM마스터PRO변액연금보험 무배당 2606',
    r1: 7.0, r2: 5.0, r1Limit: 30,
    monthlyFactor: 1.010230,
    truncateMonthly: true,
    minEntryAge: 31,
    maxStartAge: 80,
    minMonthly: 100000,
    minTotalYears: 20,
    minDeferYears: 5,
    allowedPayYears: [5, 7, 10, 12, 15, 20],
    is85Allowed: false,
    deathBaseType: 'principal_150',
    deathBenefit: '사망 당시 계약자적립액과 최저사망적립액(이미 납입한 보험료×150%, 개시 후 기수령 평생연금 차감) 중 큰 금액 지급 (지급 후 계약 소멸)',
    bondRatio: '채권비율 50% 이상 혼합펀드',
    rates: [
      { minAge: 51, maxAge: 54, male: 3.60, female: 3.40 },
      { minAge: 55, maxAge: 59, male: 4.25, female: 3.95 },
      { minAge: 60, maxAge: 64, male: 5.10, female: 4.90 },
      { minAge: 65, maxAge: 69, male: 5.65, female: 5.40 },
      { minAge: 70, maxAge: 80, male: 6.05, female: 5.85 }
    ],
    bonuses: [
      { minY: 0,  maxY: 19, pct: 0 },
      { minY: 20, maxY: 24, pct: 7.0 },
      { minY: 25, maxY: 29, pct: 14.5 },
      { minY: 30, maxY: 34, pct: 17.5 },
      { minY: 35, maxY: 39, pct: 19.5 },
      { minY: 40, maxY: 99, pct: 29.0 }
    ]
  },
  {
    id: 'im_travel',
    productType: '변액',
    name: 'IM트래블PRO',
    productName: 'iM트래블PRO변액연금보험 무배당 2606',
    r1: 7.0, r2: 5.0, r1Limit: 20,
    monthlyFactor: 1.010230,
    truncateMonthly: true,
    minStartAge: 66,
    maxStartAge: 85,
    entryAgeRule: 'travel_51_to_A_minus_15',
    minMonthly: 100000,
    minTotalYears: 15,
    minDeferYears: 5,
    allowedPayYears: [5, 7],
    is85Allowed: true,
    deathBaseType: 'max_150_base',
    deathBenefit: '사망 당시 계약자적립액과 최저사망적립액(MAX(이미 납입한 보험료×150%, 평생연금기준금액), 개시 후 기수령연금 차감) 중 큰 금액 지급 (지급 후 계약 소멸)',
    bondRatio: '채권비율 50% 이상 혼합펀드',
    rates: [
      { minAge: 66, maxAge: 69, male: 5.30, female: 5.05 },
      { minAge: 70, maxAge: 74, male: 5.55, female: 5.35 },
      { minAge: 75, maxAge: 79, male: 5.65, female: 5.45 },
      { minAge: 80, maxAge: 85, male: 5.80, female: 5.60 }
    ],
    bonuses: [
      { minY: 0,  maxY: 19, pct: 0 },
      { minY: 20, maxY: 24, pct: 5 },
      { minY: 25, maxY: 29, pct: 10 },
      { minY: 30, maxY: 34, pct: 16 },
      { minY: 35, maxY: 39, pct: 20 },
      { minY: 40, maxY: 99, pct: 30 }
    ]
  },
  {
    id: 'im_start',
    productType: '변액',
    name: 'IM스타트PRO',
    productName: 'iM스타트PRO변액연금보험 무배당 2606',
    r1: 7.0, r2: 7.0, r1Limit: 20,
    monthlyFactor: 1.010230,
    truncateMonthly: true,
    minStartAge: 35,
    maxStartAge: 80,
    entryAgeRule: 'start_minus_25_cap_30',
    minMonthly: 100000,
    minTotalYears: 25,
    minDeferYears: 5,
    allowedPayYears: [5, 7, 10, 12, 15, 20],
    is85Allowed: false,
    deathBaseType: 'principal_100',
    deathBenefit: '최저사망적립액: 기납입보험료 (개시 후 기수령연금 차감)',
    bondRatio: '채권비율 50% 이상 혼합펀드',
    rates: [
      { minAge: 35, maxAge: 39, male: 2.50, female: 2.30 },
      { minAge: 40, maxAge: 44, male: 2.90, female: 2.70 },
      { minAge: 45, maxAge: 49, male: 2.90, female: 2.70 },
      { minAge: 50, maxAge: 54, male: 3.30, female: 3.10 },
      { minAge: 55, maxAge: 59, male: 4.25, female: 3.95 },
      { minAge: 60, maxAge: 64, male: 5.05, female: 4.85 },
      { minAge: 65, maxAge: 69, male: 5.60, female: 5.35 },
      { minAge: 70, maxAge: 80, male: 5.95, female: 5.75 }
    ],
    bonuses: [
      { minY: 0,  maxY: 24, pct: 0 },
      { minY: 25, maxY: 29, pct: 15 },
      { minY: 30, maxY: 34, pct: 18 },
      { minY: 35, maxY: 39, pct: 20 },
      { minY: 40, maxY: 99, pct: 30 }
    ]
  },
  {
    id: 'kdb_nonvar',
    productType: '비변액',
    name: 'KDB비변액',
    productName: 'KDB더! 행복플러스UP연금보험(보증형)2611',
    r1: 7.0, r2: 5.0, r1Limit: 20,
    monthlyFactor: 1.009068,
    advDeclaredRate: 2.0,
    advMonthlyFactor: 1.010189,
    maxStartAge: 80,
    minMonthly: 100000,
    minTotalYears: 15,
    minDeferYears: 5,
    allowedPayYears: [5, 7, 10, 12, 15, 20],
    is85Allowed: false,
    deathBaseType: 'base',
    deathBenefit: '연금기준액 (100세 보증형 · 개시 후 기수령연금 차감)',
    bondRatio: '해당없음 (비변액 · 공시이율+최저보증)',
    rates: [
      { minAge: 55, maxAge: 59, male: 3.98, female: 3.76 },
      { minAge: 60, maxAge: 64, male: 4.57, female: 4.39 },
      { minAge: 65, maxAge: 69, male: 4.95, female: 4.71 },
      { minAge: 70, maxAge: 74, male: 5.38, female: 5.17 },
      { minAge: 75, maxAge: 80, male: 5.61, female: 5.40 }
    ],
    bonuses: [
      { minY: 0,  maxY: 19, pct: 0 },
      { minY: 20, maxY: 24, pct: 13.0 },
      { minY: 25, maxY: 29, pct: 23.5 },
      { minY: 30, maxY: 39, pct: 27.0 },
      { minY: 40, maxY: 99, pct: 35.0 }
    ]
  },
  {
    id: 'shinhan',
    productType: '비변액',
    name: '신한라이프',
    productName: '신한 ONE더라이프2607',
    r1: 7.0, r2: 5.0, r1Limit: 20,
    monthlyFactor: 1.010230,
    maxStartAge: 80,
    minMonthly: 300000,
    minTotalYears: 15,
    minDeferYears: 5,
    allowedPayYears: [5, 7, 10, 12, 15, 20],
    is85Allowed: false,
    deathBaseType: 'principal_150',
    deathBenefit: '연금개시 전·후 피보험자 사망 시 「사망 당시의 계약자적립액과 최저사망지급금 중 큰 금액」 지급 (지급 후 계약 소멸)',
    bondRatio: '해당없음 (비변액 · 최저 30만원)',
    rates: [
      { minAge: 55, maxAge: 59, male: 3.06, female: 2.92 },
      { minAge: 60, maxAge: 64, male: 3.30, female: 3.15 },
      { minAge: 65, maxAge: 69, male: 3.68, female: 3.50 },
      { minAge: 70, maxAge: 74, male: 4.25, female: 4.05 },
      { minAge: 75, maxAge: 80, male: 5.25, female: 5.03 }
    ],
    bonuses: [
      { minY: 0,  maxY: 19, pct: 0 },
      { minY: 20, maxY: 24, pct: 5 },
      { minY: 25, maxY: 29, pct: 15 },
      { minY: 30, maxY: 34, pct: 20 },
      { minY: 35, maxY: 39, pct: 30 },
      { minY: 40, maxY: 44, pct: 35 },
      { minY: 45, maxY: 54, pct: 50 },
      { minY: 55, maxY: 99, pct: 60 }
    ]
  },
  {
    id: 'im_safe',
    productType: '비변액',
    name: 'IM세이프',
    productName: 'iM 세이프PRO연금보험 무배당 2601',
    r1: 7.0, r2: 5.0, r1Limit: 20,
    monthlyFactor: 1.010230,
    truncateMonthly: true,
    minStartAge: 50,
    maxStartAge: 80,
    minMonthly: 200000,
    minMonthlyByPayYears: { 5: 500000, 7: 500000, 10: 300000, 12: 300000, 15: 200000, 20: 200000 },
    minTotalYears: 15,
    minDeferYears: 5,
    allowedPayYears: [5, 7, 10, 12, 15, 20],
    is85Allowed: false,
    deathBaseType: 'age15_rule',
    deathBenefit: '최저사망적립액: 만15세 미만 기납입보험료 / 만15세 이상 연금기준금액 (개시 후 기수령 100세연금 합계 차감, 0 미만 시 0)',
    bondRatio: '해당없음 (비변액 · 5·7년납 50만 / 10·12년납 30만 / 15·20년납 20만)',
    rates: [
      { minAge: 50, maxAge: 54, male: 3.00, female: 2.80 },
      { minAge: 55, maxAge: 59, male: 3.50, female: 3.30 },
      { minAge: 60, maxAge: 64, male: 4.20, female: 4.00 },
      { minAge: 65, maxAge: 69, male: 4.60, female: 4.40 },
      { minAge: 70, maxAge: 74, male: 4.90, female: 4.70 },
      { minAge: 75, maxAge: 80, male: 4.90, female: 4.70 }
    ],
    bonuses: [
      { minY: 0,  maxY: 19, pct: 0 },
      { minY: 20, maxY: 24, pct: 13 },
      { minY: 25, maxY: 29, pct: 25 },
      { minY: 30, maxY: 34, pct: 30 },
      { minY: 35, maxY: 39, pct: 35 },
      { minY: 40, maxY: 99, pct: 42 }
    ]
  },
  {
    id: 'kb',
    productType: '비변액',
    name: 'KB라이프',
    productName: 'KB 100세든든연금보험2609',
    r1: 7.0, r2: 5.0, r1Limit: 20,
    monthlyFactor: 1.010230,
    maxStartAge: 85,
    minMonthly: 100000,
    minTotalYears: 20,
    minDeferYears: 5,
    allowedPayYears: [5, 7, 10, 12, 15, 20],
    is85Allowed: true,
    deathBaseType: 'principal_100',
    deathBenefit: '납입보험료 기준',
    bondRatio: '해당없음 (비변액 · 공시이율+최저보증)',
    rates: [
      { minAge: 55, maxAge: 59, male: 3.23, female: 3.07 },
      { minAge: 60, maxAge: 64, male: 3.68, female: 3.46 },
      { minAge: 65, maxAge: 69, male: 4.08, female: 3.86 },
      { minAge: 70, maxAge: 74, male: 4.48, female: 4.34 },
      { minAge: 75, maxAge: 85, male: 5.30, female: 5.22 }
    ],
    bonuses: [
      { minY: 0,  maxY: 24, pct: 0 },
      { minY: 25, maxY: 29, pct: 15 },
      { minY: 30, maxY: 34, pct: 25 },
      { minY: 35, maxY: 39, pct: 40 },
      { minY: 40, maxY: 44, pct: 45 },
      { minY: 45, maxY: 99, pct: 60 }
    ]
  }
]
};
