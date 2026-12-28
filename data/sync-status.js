/* 든든파트너스 · 연금 비교 웹앱 — 백데이터 점검 상태
 *
 * 주간 점검 액션(scheduled-actions/🔄-연금-웹앱-주간-백데이터-점검)이 이 파일만 갱신합니다.
 *   lastChecked : 마지막으로 원본 자료를 확인한 날짜 (YYYY-MM-DD)
 *   needsUpdate : true 이면 화면 상단에 '원본 백데이터 업데이트 필요함' 배지가 뜹니다.
 *   updatedAt   : 원본에서 변경이 감지된 날짜 (YYYY-MM-DD, 없으면 '')
 *   summary     : 배지에 함께 보여 줄 변경 요약 (예: '탭 ⑥ 확정금리 2건 변경')
 *   tabs        : 선택 — 변경이 감지된 탭 목록 [{ tab: 'monthly', label: '탭 ⑥ 매월 적립형', summary: '...' }]
 *
 * 응답 형식은 window.APP_SYNC_STATUS 하나이며, 값이 없거나 파일을 못 읽어도 앱은 그대로 동작합니다.
 */
window.APP_SYNC_STATUS = {
  lastChecked: '2026-12-28',
  needsUpdate: true,
  updatedAt: '2026-12-28',
  summary: '탭 ⑥ 원본 필드 5건 추가/변경(IM마스터PRO 최소가입나이 31세, KDB 선지급 공시이율 2.0%·월환산계수 1.010189)',
  tabs: [
    {
      tab: 'monthly',
      label: '탭 ⑥ 매월 적립형',
      summary: 'im_master.minEntryAge=31, kdb/kdb_nonvar advDeclaredRate=2.0 · advMonthlyFactor=1.010189'
    }
  ]
};
