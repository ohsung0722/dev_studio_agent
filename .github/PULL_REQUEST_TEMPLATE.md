## 📌 관련 이슈
머지 시 닫을 이슈는 번호 앞에 `Closes`를 붙여주세요.
ex) `Closes #2`

## 🧭 버전 / 퀘스트
- 버전: V1
- 퀘스트: Q

## 🛠️ 작업 내용
- [ ] 작업1
- [ ] 작업2

## ✅ 평가 사례 확인 (EVALUATION.md)
통과한 사례에 체크해주세요. 이번 PR과 무관한 사례는 지워도 됩니다.
- [ ] D-N1 `list_issues(PROJ-001)` → ISSUE-001·002·003
- [ ] D-N2 `list_issues(PROJ-001, IN_PROGRESS)` → ISSUE-002만
- [ ] D-N3 `create_issue(PROJ-001, 오류 메시지 수정, HIGH)` → 새 ID, TODO 한 건 추가
- [ ] D-N4 `update_issue_status(ISSUE-001, IN_PROGRESS)` → TODO → IN_PROGRESS
- [ ] D-N5 `update_issue_status(ISSUE-002, DONE)` → IN_PROGRESS → DONE
- [ ] D-E1 `create_issue(PROJ-999, ...)` → NOT_FOUND, 이슈 3건 유지
- [ ] D-E2 `update_issue_status(ISSUE-001, CANCELLED)` → INVALID_INPUT
- [ ] D-E3 `update_issue_status(ISSUE-001, DONE)` → INVALID_TRANSITION
- [ ] `python main.py` 자연어 요청으로 도구 호출·최종 응답 확인

## 🎯 리뷰 포인트
중점적으로 봐줬으면 하는 부분을 적어주세요. 없다면 비워도 됩니다.

## ⏳ 작업 시간
추정 시간:
실제 시간:
이유: 차이가 많이 난다면 적어주세요.
