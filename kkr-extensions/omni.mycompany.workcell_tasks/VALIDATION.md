# Robot Workcell Tasks — 검증 기록

## 0.6.0 배치 조건 — 실제 Start 거절·복구·물리 실행 통과

2026-11-09: 기존 Grid, Jetbot, KLT bin, aluminum pallet로 만든 Guarded
Logistics에서 선택적 배치 조건을 검사했다. Check Setup은 Stage와 세션을
변경하지 않았고 Bind는 최신 조건으로 준비됐다. 이후 팔레트를 옮겨 간격을
0.099942 m로 줄이자 실제 Start가 0.25 m 조건 위반으로 거절됐다. 로봇
제어기·엔진·제어/접촉 구독은 초기화되지 않았고 바퀴 목표 속도는 0이었다.

팔레트 위치를 정확히 복원한 뒤 같은 ready 세션의 Start가 실행 직전
`start_before_commands` 검사와 실제 제동을 통과했다. 접근 0.682704 m,
제동 0.001498 m, 정지 거리 0.418156 m, 접촉 힘 0 N이었다. 독립 PhysX
관측 296개가 연속 이동과 바퀴 회전을 확인했다. 실제 Export 버튼으로
저장한 JSON은 UI·Stage·세션 결과와 같았다. 최종 화면 두 장을 검토했다.

Isaac 6.2.0(배포본 내부 표기 6.2.0-rc.14), Kit 110.4에서 검증했다.
의도한 거절 구간 ERROR 1개, 정상 물리 구간 WARN/ERROR 0개다. 카메라
자세와 표시 설정을 복원했고, 외부 에셋의 기존 구조를 보존했다. 카메라
표시 복원이 추가한 guide prim 두 개는 별도 근거에 명시했다. 소유 Stage와
작업 자원을 정리하고 앱을 종료했다. 부모는 임시 workspace 설정을 원복했다.

전체 품질 검사 통과: 2,541 passed / 15 skipped, lint/type/lock/compile,
MCP/catalog, 공개 경로 검사, wheel 및 의존성 감사. 정적 USD AABB 검사이며
이동 중 충돌 회피 보증은 아니다. 이 대표 작업 외 12개 작업 전체의 새 물리
검증도 아니다. [패키지·검증 근거](../../docs/artifacts/logistics-workflow-2026-11-09/README.md#guarded-workcell-060).

## 재사용 검증 어댑터 — 원본 Spawn·생성 Bind 통과

2026-11-07: 별도 네이티브 검증 어댑터로 원본 패널 Spawn과 자동 생성한
Runner Binding Proof의 외부 Jetbot Bind를 각각 4단계 검증했다. 실제 UI
설정 저장·로드, Check Setup, 실행, 측정값과 Stage/Export 일치, Cleanup,
카메라 복원을 확인했다. 최종 화면 7장을 직접 검토했고 소유 앱을 종료했다.
원본/Bind의 접근 거리는 각각 0.642008/0.642020 m, 제동 거리는
0.001498/0.001499 m, 정지 여유는 0.416341/0.416329 m, 접촉은 0이었다.

UI Cleanup은 외부 로봇·fixture를 보존한다. SDK가 접촉 관측 준비에 추가한
PhysxRigidBodyAPI와 sleepThreshold=0, 물리 자세까지 원복하는 기능은 아니다.
별도 시험 fixture는 소유 토큰으로 제거했다. 누적 console WARN 22 / ERROR 0과
비구조화 시작 경고 3개는 앞선 실패 실행을 포함한다. 컨트롤러·버전은 바꾸지
않았으며 대표 제동 작업 외의 전체 물리 검증으로 확대하지 않는다.

초기 세 번의 실패와 수정 이유는 그대로 보존했다. 아래 Stage binding의
34/35 실패 기록도 변경하지 않는다. 최종 근거·소스·검증 범위 (로컬 `../../docs/artifacts/workflow-extension-2026-11-07/workcell-runner/validation-summary.json`).

## 0.5.0 Stage binding — 기능 통과, 검증용 카메라 복원 실패

2026-11-07: 기존 로봇/fixture 경로를 JSON에 직접 입력해야 했던 경로에
Stage 선택 도우미를 추가했다. 하나의 로봇 선택, 순서 있는 fixture 추가,
마지막 fixture 제거, 경로만 초기화를 제공한다. 관련 390개 검사와 Ruff가
통과했다. 실제 USD 계층 바이트·입력 설정 보존, 빈/복수/잘못된 선택·중복·
겹침·초과 거절, 부분 설정 및 원본/생성 패널의 callback 경계를 검사했다.
전체 선택 품질 검사 8개와 2,379 passed / 15 skipped도 통과했다. 의존성은
변경하지 않아 감사를 반복하지 않았다. 엔진·runtime·compat·물리 판정은
바꾸지 않았다. 아래 최종 소스의 후속 결과와 초기 결과를 구분한다.

첫 native 실행은 기본 490x800 창에서 여러 설정 영역을 펼치면 Export가
아래로 잘리는 문제를 발견했다. 영역을 접는 진단 우회는 최종 통과로 인정하지
않았다. 패널만 수정해 한 번에 한 설정 영역을 열고 입력 값을 보존한다.
수정 후 관련 검사 89개와 전체 2,380 passed / 15 skipped, 품질 검사 8개가
통과했다. 최종 native 후속 검증은 별도 소스 해시로 수행했다.

Isaac 6.2.0 / Kit 110.4에서 최종 검사 35개 중 34개 통과, 카메라 자세
복원 1개 실패다. Stage 선택·초안 변경·저장/불러오기·Check Setup에서 루트와
세션 레이어 바이트 및 런타임 세션이 보존됐다. 두 fixture의 순서와 잘못된
선택·중복·겹침 거절은 변경되지 않은 helper의 초기 증거로 유지한다. 최종
490x800 창은 한 영역만 펼쳐지고 모든 제목·활성 버튼이 안에 들어오며 결과
영역도 24.43/34.43/70.43 UI 단위로 남는다. 작지만 스크롤 가능하다.

수정 후 실제 Bind/Start의 접근 0.642020 m, 제동 0.001499 m, 정지 여유
0.416329 m와 장애물 접촉 0을 확인했다. Task setup에서 Export를 바로 열어
실제 결과와 동일한 JSON을 저장했다. Cleanup은 외부 로봇·fixture·sentinel과
세션 바이트를 보존했다. 별도 fixture 소유권 제거, 생성 창만 reload,
공유 guard, 리소스 종료, 검색 경로·extension·선택·카메라 표시 복원도 통과했다.
소유 앱 종료 후 Kit inventory는 0이다. 최종 8장과 초기 결과 5장, 잘림
진단 1장을 직접 검토했다. 개인 정보가 있는 패널 캡처는 해시만 공개한다.

**남은 실패:** worker의 카메라 복원 helper가 루트 레이어에 자세를 썼지만
더 강한 세션 레이어 값이 남아 합성된 자세는 복원되지 않았다. 사용자 Stage는
교체하지 않았고 해당 Stage는 종료된 앱의 익명 시험 Stage였다. 닫힌 Stage를
다시 만들어 과거 실패를 통과로 바꾸지 않는다. 이후 자동 검증은 작성 레이어와
합성된 값을 확인한 뒤 종료해야 한다. 이 관측은 제품 카메라 API 결함의 증거가 아니다.

전체 console WARN 36 / ERROR 1(의도한 소유권 거절), 최종 물리 capture
구간은 0/0이다. header 재구성 뒤 SDK 상태 조회의 stale-widget 경고 14건과
초기 helper/기록 실패도 보존했다. 대표 Jetbot 외의 물리 검증·임의 로봇 호환을
주장하지 않는다. 전체 근거와 의존성 고정 예제 (로컬 `../../docs/artifacts/workflow-extension-2026-11-07/workcell-binding/validation-summary.json`).

## 0.4.0 Check Setup — 읽기 전용 검사·대표 외부 Bind 검증 통과

2026-11-07: 실행 전에 설정을 검사할 경로가 없어 Spawn / Bind 도중에만
조건 오류를 알 수 있었다. 새 Check Setup은 세션을 만들지 않고 기존
Spawn 사전조건·Bind 구조·데모 배치 검사를 재사용한다. 성공도 정적 snapshot이며
물리 결과와 구별한다. 설정 변경 표시와 실제 Spawn의 재검사도 검증한다.
관련 회귀 검사 776개와 Ruff가 통과했다. 전체 품질 검사 8개와
2,360 passed / 15 skipped를 확인했다. 의존성 lock은 변경하지 않았다.
첫 실행의 AST 추출 테스트는 새로
분리한 사전조건 함수를 포함하지 않아 실패했고 실제 함수까지 실행하도록
수정했다. 초기 테스트 코드의 Ruff 오류도 수정했다. 물리 제어기와 판정은
변경하지 않았다.

Isaac 6.2.0 (startup 6.2.0-rc.14) / Kit 110.4.0에서 30개 native 검사를
통과했다. 실제 Check Setup 버튼의 정상·JSON/스키마 오류·없는 로봇·PLAY
거절에서 Stage와 세션 바이트가 보존됐다. 외부 Jetbot/장애물의 정상 Bind
검사와 접촉 보고 설정 오류 거절을 확인했고, 검사 자체는 오류를 고치지 않았다.
원래 설정을 정확히 복원한 뒤 검사가 통과했다. 설정 편집은 이전 결과를
stale로 표시하며, 이전 검사 통과 후 PLAY로 바꿔도 실제 Bind는 거절했다.

STOP Bind → PLAY Start의 기존 제동 기준은 성공했다: 접근 0.642020 m,
제동 0.001499 m, 정지 여유 0.416329 m. Check Setup 결과를 표시한 뒤에도
Export는 실제 물리 결과를 저장했다. 원본 창은 다른 세션이 사용 중인 로봇을
거절했다. Cleanup은 진단 lease만 제거하고 외부 로봇·fixture·sentinel·세션을
보존했다. 별도 소유한 시험 fixture 제거, 카메라 표시 복원, 생성 창만 reload,
공유 guard 유지와 재검사도 통과했다. 임시 extension·검색 경로를 복원하고
소유 앱을 종료했으며 마지막 Kit 프로세스 수는 0이다. 최종 화면 7장을 검토했다.

native WARN 18 / ERROR 2: 초기 준비 helper의 import 실패 뒤 등록되지 않은
extension 활성화 시도 1건과 의도한 PLAY Bind 거절 1건이다. 물리·Cleanup
capture 구간은 0/0이며 전체 무오류 주장은 하지 않는다. 초기 helper/활성화,
잘못된 카메라 프레이밍과 기록 도구 실패도 보존했다. 대표 Jetbot 검증이며
12종 재검증·임의 로봇 지원·카메라 SDK 문제 해결을 뜻하지 않는다. Check Setup은
DOF 초기화·물리 reach/contact·실행 성공을 검증하지 않으며 Stage 변경 뒤에는
다시 검사해야 한다. 근거·0.4.0 의존 생성 예제 (로컬 `../../docs/artifacts/workflow-extension-2026-11-07/workcell-preflight/validation-summary.json`).

## 0.3.0 설정된 workflow 패널 — 대표 Jetbot 검증 통과

2026-11-07: 패널의 제목·작업 목록·초기 설정을 구성할 수 있다. 생성기는
기존 Task setup을 검증하고 Workcell Tasks 0.3.0에 정확히 의존하는 작은
extension을 만든다. 원본과 생성 창은 실행·로봇 소유권 제어를 공유한다.
생성 창은 공유 Inspector guard를 종료하지 않는다. 로봇 엔진·scene·compat와
물리 판정은 수정하지 않았다. 관련 회귀 검사 758개가 통과했다.
전체 테스트는 2,342 passed / 15 skipped다. 선택 품질 검사 8개가 두 기록된
실행에 걸쳐 통과했다. 첫 실행은 검증용 임시 workspace 경로가 남아 있어
public hygiene에서 중단됐고, 실제 MCP 바인딩 확인 후 설정을 원래 바이트로
복원하고 해당 검사와 남은 검사를 재개했다. 의존성 lock은 바뀌지 않았다.

Isaac 6.2.0 (startup 6.2.0-rc.14), Kit 110.4.0의 새 생성 창은 24개 native
검사를 통과했다. 실제 Spawn/Start, 제동 성공, Export, Save/Load Setup,
다른 작업 설정 거절, 생성 창만 reload, 공유 guard와 원본 창 유지, 소유
station Cleanup을 검증했다. 접근 0.642020 m, 제동 0.001499 m, 정지 여유
0.416329 m이며 기존 물리 판정 기준은 유지했다. 화면 5장을 직접 검토했다.
원본 창에는 station이 생기지 않았고 Cleanup은 외부 sentinel·세션 바이트를
보존했다. 카메라 표시·extension·검색 경로를 복원하고 소유 앱을 종료했다.

native 로그 WARN 18 / ERROR 0, 물리·Cleanup capture 구간은 각각 0/0이다.
기존 animation-graph 경고와 muted USD 진단 한계는 남는다. 첫 read-only
경로 관측의 미지원 get_paths 호출 오류도 보존했다. 임시 캡처는 도구 고정
비동기화 경로에서 task scratch로 복사했다. 이 결과는 대표 제동 작업의
생성 창 검증이며 12종 재검증이나 카메라 SDK 문제 해결을 뜻하지 않는다.
근거·생성 예제 (로컬 `../../docs/artifacts/workflow-extension-2026-11-07/workcell/validation-summary.json`)를 참조한다.

## 0.2.1 카메라 표시·Cleanup 복구 — 일부 통과, SDK 재생성 제한

2026-11-07: 공식 Show > Cameras 액션이 큰 카메라 메시를 제거하지만 세션의
빈 상위 over와 Camera의 `kind=component`를 남기는 것을 재현했다.
`scene.py`는 그 정확한 세션 구조만 허용하고 **세션 바이트를 바꾸지 않은 채**
소유 작성 레이어를 제거한다. 다른 속성·관계·참조·정의된 자식·메타데이터가
있으면 여전히 거절한다. Cleanup 오류에 공식 메뉴를 통한 복구 안내를 추가했다.

최종 Workcell 관련 **706개**와 전체 **2,233 passed / 15 skipped**를 확인했다.
선택 품질 gate 8개(lock, Ruff, mypy, compile, MCP sync, hygiene, tests, wheel)가
통과했다. 의존성은 변경하지 않아 취약점 감사를 반복하지 않았다.

실제 Isaac 6.2의 0.2.1 UI 검증 결과:

- 가이드가 켜진 경우와 테스트용 사용자 메타데이터가 있는 경우 모두 Cleanup이
  거절됐으며 소유·세션 레이어와 외부 sentinel이 보존됐다.
- 공식 액션으로 가이드를 숨기고 테스트 메타데이터만 되돌린 후 Cleanup은
  소유 spec·로봇·fixture를 제거했다. 세션 바이트가 그대로였고 세션 상태는
  empty, 모든 작업 리소스는 닫혔다. 정의되지 않은 빈 경로만 남았다.
- 이후 표시 복원 시 Kit가 그 경로에 가이드 참조를 재생성했다. 가이드와
  조상은 IsDefined=false이고 캡처에서 보이지 않았으나 **가이드 재생성 금지
  검사는 실패**다. IsActive·일반 Traverse·bounds는 미수집이다.
- 별도 새 Stage에서 **Spawn 전에 표시 끄기 → Spawn → Cleanup → 표시 복원**은
  루트·가이드·작업 형상 없이 통과했고 외부 sentinel을 보존했다.
- 잔여 메타데이터가 있는 복구 Cleanup 뒤에는 새 owner/root를 부여해 다음
  Spawn이 기존 경로를 채택하지 않게 했다. 같은 Stage·패널·TaskSession에서
  두 번째 Spawn과 Cleanup이 통과했고 기존 세션 메타데이터·sentinel을 보존했다.
  두 번째 루트는 완전히 없어졌고, 이 일반 Cleanup은 identity를 유지했다.
  마지막 표시 복원은 증거를 저장한 테스트 Stage를 닫은 뒤 빈 Stage에서 수행했다.

물리 실행·제어기 기준은 변경하거나 재검증하지 않았다. 앞선 0.2.0 설정·물리
결과와 이번 표시·정리 검사를 구분한다. 초기 진단과 수정 후 실패 증거도
보존했다. 전체 근거 (로컬 `../../docs/artifacts/workcell-camera-2026-11-07/validation-summary.json`)
및 각 PNG를 참조한다. SDK의 기존 가이드 재생성 경로는 미해결이며,
새 작업에서는 검증된 Spawn 전 표시 끄기 순서를 사용한다.

## 0.2.0 작업 설정·Inspector 통과, 화면·Cleanup 미완료

2026-11-07: `setup_file.py`와 패널의 Task setup을 추가했다. 저장은 편집한
설정을 기존 TaskConfig로 검증하고 기본값을 확장한 새 JSON 파일을 만든다.
불러오기는 전체 문서 검사 후 작업 선택과 설정만 변경한다. 결과 snapshot,
Stage, 로봇 제어기는 복원·실행하지 않는다. 기존 파일 덮어쓰기와 남아 있는
대상 station의 설정 교체를 거절한다. 제어기·fixture·물리 성공 판정은 변경하지 않았다.

설정/패널 단위 검사 34개와 호환성 검사를 합한 145개가 통과했다. 전체 선택
품질 gate는 lock·Ruff·mypy·compile·MCP sync·public hygiene·wheel과
**2,213 passed / 15 skipped**를 기록했다. 의존성은 바뀌지 않아 기존 감사는
반복하지 않았다. 첫 gate의 임시 경로 전달 오류와 여섯 카탈로그 검사 실패는
별도로 보존하고, 절대 경로를 올바르게 전달한 gate와 구분했다.

첫 Isaac 6.2 실행은 설치된 Schema UI 0.4.1을 기존 가드가 거절하여 설정/Stage
검증 전에 중단했다. 설치 소스에서 분리된 비동기 생성·표시 상태 처리를
검토하고 일곱 메서드 AST 계약을 추가했다. 갱신 중 요청과 창 재개 후 새
작업 소유권을 보존하며 기존 executor 종료 대기·main-thread 검사를 유지한다.
수정 후 실제 Inspector의 일곱 AST·소스 지문이 일치했고, 갱신 횟수는
0→3, 모두 main thread이며 갱신 오류는 0이었다. reload 후 기존 adapter도
정상 재사용됐다. 설치된 SDK 파일은 수정하지 않았다.

Isaac Sim 6.2 / Kit 110.4에서 실제 Save Setup·Load Setup, 덮어쓰기와 잘못된
결과 파일 거절, reload 후 디스크 설정 재사용, retained station 교체 거절이
통과했다. 설정 불러오기 자체는 Stage·세션을 만들지 않았다. 저장한
`obstacle_brake`, `origin=[3,0,0]`으로 명시적 Spawn/PLAY/Start를 수행해
접근 0.642020 m, 제동 0.001499 m, 정지 거리 센서값 0.416329 m로
`succeeded`를 기록했다. 새 결과 Export는 0.2.0과 실행 설정·runtime SHA가
일치했다. 이 결과는 대표 Jetbot 한 작업이며 12종 전체의 6.2 재검증이 아니다.

**전체 acceptance는 실패다.** 최종 화면에서 Jetbot을 가린 큰 물체는
`OmniverseKitViewportCameraMesh/CameraModel` 표시용 메시였다. 실제 점 경계는
약 1.0×0.367×0.649 m이지만 빈 authored extent 때문에 일반 USD bbox에서
제외됐다. 로봇 차체가 넘어진 증거로 해석하지 않는다. 같은 메시가 세션
레이어에 만든 추가 station-root opinion 때문에 Cleanup도 보호 가드에서
거절됐다. 해당 opinion을 임의 삭제하거나 가드를 완화하지 않았다.

부모와 worker가 초기·최종·확인 이미지를 검토했다. 아래쪽에서 찍힌
`final-other-view.png`는 진단용 실패 캡처이며 acceptance에서 제외했다.
물리 실행 구간 WARN/ERROR는 0/0, 전체 native 세션은 14/1이며 ERROR는
Cleanup 거절이다. sentinel은 보존됐고 소유 Kit는 종료됐다. 작업 루트의
정상 Cleanup 성공으로 기록하지 않는다. 임시 workspace config는 원래 SHA로
복원했다. 근거는 보존 기록 (로컬 `../../docs/artifacts/workcell-setup-2026-11-07/validation-summary.json`)에 있다.

다음 검증은 공식 viewport Cameras 표시 경로로 gizmo 표시·추가 opinion의
수명주기를 확인하고 실제 로봇 화면과 정상 Cleanup을 입증하는 것이다.
이 문제를 해결하기 전 0.2.0의 전체 Isaac 6.2 호환성이나 배포 완료를 선언하지 않는다.

**2026-09-07 / 0.1.0 로컬 물리 검증과 0.1.1–0.1.3 호환성·버전 메타데이터 수정의 범위를 구분한다.** 아래 기본 12종의 API 물리 실행, UI catalog 12개, 대표 Jetbot 실행, Franka 실행 중 Stop, retained station 선택적 Cleanup, 외부 버튼 Bind·전체 물리 실행·실제 Export·최종 정리는 0.1.0에서 검증했다. 이후 변경은 다음 항목에 명시한다. UI·Bind 검사는 대표 사례 범위이며 12종 전체 UI/Bind 실행을 뜻하지 않는다. ZIP 지문과 TwinX의 실제 등록·배포 결과는 패키지 밖 별도 release/deployment 기록에서 관리한다.

## 0.1.3 Export 버전 일치

0.1.2 외부 게시 전에 `runtime.py`의 고정된 `VERSION = "0.1.0"`이 발견됐다. snapshot과 Export가 이 값을 사용하므로 별도 component 버전으로 해석하지 않고 수정했다. 0.1.3은 Kit Python 3.12의 표준 `tomllib`으로 패키지의 `config/extension.toml`을 읽어 버전을 얻는다. 0.1.2 ZIP은 로컬 이력으로 보존하고 외부에 게시하지 않았다. `runtime.py` 변경은 이 버전 읽기와 import뿐이며 모든 물리 제어·판정 함수는 같다. `compat.py`는 검증한 0.1.2와 동일하고 그 외 Python 7개는 0.1.0과 byte 단위로 같다. 현재 배포 결과는 0.1.3 exact artifact에 대해 별도 기록해야 한다.

0.1.3 전체 품질 검사는 **1859 passed / 16 skipped / 67.50 s / exit 0**이며 모든 선택 gate가 통과했다. `workcell-full-quality-export-version-20260907.log` SHA `88bdf99fcc0fa9f78efe3642ed7b0bd9e6b125735229f88e0628b04eddef02ec`가 근거다. focused runtime 133개와 compat 106개는 전체 검사에 포함된다. runtime SHA `bd4a1dcfd76d94ff641dedd13de0b4c1a8f94ad2062eb3daeb28781716eb536a`, TOML SHA `be930b1f3e823d6d373d5900a7af47702885826cf6fb2556046ed8cdbfbe3a25`이며, `runtime-export-version-parent-review-0.1.3-20260907.json` SHA `5925cd9efaeb158ea34199ce70aa997a84e5fc1b3296db9959d8c84e1d1282b5`는 import·버전 할당 외 원본과 전체 AST 일치를 기록한다.

## 0.1.2 Kit 메타데이터 접근 수정

0.1.1 원격 6.0.0 canary는 Schema UI 0.3.4와 일치하는 다섯 AST를 가지고도 버전 검사에서 거절됐다. 설치 SDK binding과 [Kit 110.1.1 ExtensionManager 문서](https://docs.omniverse.nvidia.com/kit/docs/kit-manual/110.1.1/omni.ext/omni.ext.ExtensionManager.html)는 `get_extension_dict()`가 `carb.dictionary.Item`을 반환한다고 명시한다. 0.1.1에 추가한 `isinstance(..., dict)` 검사는 이 공개 계약과 충돌했다.

0.1.2는 metadata와 package의 [공개 `get(path, default)` 메서드](https://docs.omniverse.nvidia.com/kit/docs/kit-manual/110.1.1/carb.dictionary/carb.dictionary.Item.html)로 값을 읽는다. 실제 문자열 버전·다섯 AST·owner·executor·취소 보호·유지된 adapter 재검사를 보존한다. 실행 파일 변경은 `compat.py`와 버전만 올린 TOML이며 나머지 Python 8개는 0.1.0과 동일하다. 실제 native 객체와 원격 profile의 동작은 별도 배포 기록에서 확인한다. 단위 테스트용 대체 객체를 native 실행 증거로 해석하지 않는다.

0.1.2 전체 품질 검사는 **1858 passed / 16 skipped / 67.78 s / exit 0**이며 Ruff·mypy·compile·catalog sync·공개 hygiene·wheel·dependency audit도 통과했다. `workcell-full-quality-native-item-20260907.log` SHA `11b9f72f2e3ee0919850ef024961f904432d1d78e60df13941e925125896aec3`가 근거다. 기존 80개와 Item 회귀 26개를 합한 focused 106개는 전체 검사에 포함된다. 실행 지문은 `compat.py` SHA `b19eadffc53f7c8672e71fdb22c6426886f2cbc04488de9c02f7d192a0d0b299`, TOML SHA `eaa1a34449a3ed9778b63348a259e70c717d69dc893039da6c6359e348238e16`이다.

## 0.1.1 Inspector 호환성 수정

원격 Isaac Sim 6.0.1의 실제 설치 Schema UI는 **0.3.5**였다. 0.1.0은 패키지 버전 검사에서 이를 거절했다. 실제 SDK의 생성자·refresh scheduling·deferred refresh·destroy·동기 refresh 다섯 메서드를 읽고, docstring·formatting을 제외한 AST SHA가 기존 0.3.4 계약과 모두 같음을 확인했다. `schema-ui-0.3.5-parent-contract-review.json` SHA `fb21c818f528ce3eda124986ca4ab4cb9fd5a104d9211d0724a31b66560770bd`에 설치 소스 지문과 AST를 결합했다.

0.1.1은 두 버전의 명시적인 AST 계약을 선택하고 실제 버전·계약을 상태에 기록한다. 준비 이후 metadata 버전·소유자·계약 변경도 거절한다. 기존 executor 배출, main-thread refresh, 호출자 취소 보호는 유지한다. 새로 허용한 버전에서의 실제 Inspector·Spawn·물리 실행은 원격 배포 감사에 별도로 기록해야 하며 이 정적 계약 확인만으로 지원 profile을 선언하지 않는다.

변경한 실행 파일은 `compat.py`와 버전만 올린 `config/extension.toml`이다. 나머지 Python 8개는 아래 0.1.0 freeze와 byte 단위로 같다. 아래 source10·전체 검사·물리 증거를 0.1.1 전체 source에서 재실행한 결과로 해석하지 않는다. 0.1.1의 정적 검사와 ZIP 지문은 외부 release 감사에서 결합한다.

0.1.1 전체 품질 검사는 **1832 passed / 16 skipped / 70.01 s / exit 0**이며 Ruff·mypy·compile·catalog sync·공개 hygiene·wheel·dependency audit도 통과했다. `workcell-full-quality-schema-ui035-20260907-retry1.log` SHA `7eacdaa003c7e15518088a1dfc32529ccf60b7461549106018caeed1565a4b47`가 근거다. 두 SDK 계약에 대한 focused 검사 80개는 이 전체 검사에 포함되며 별도로 합산하지 않는다. 실행 지문은 `compat.py` SHA `144f577358dd67852b559ac1278ea63fb21f150d58ef3c7c575bd11469b0b5e2`, TOML SHA `690805c638f535142185f5c1d2d1fc4257cc4912f3c668d7a3e655ca03c1d6f3`다. 첫 gate의 임시 실행 도구 두 곳에서 나온 E731 스타일 오류는 원본을 보존하고 동등한 함수 정의로 수정했으며 해당 도구를 재실행하지 않았다.

`omni.mycompany.workcell_tasks`는 Franka Panda 작업 8종과 Jetbot 작업 4종을 제공한다. 실제 NVIDIA robot/Grid asset을 사용하며 버튼·서랍·해치·패널·장애물 등은 측정을 위한 primitive 실험 fixture다. 기존 robot_tasks/conveyor_loop와 별개다. 아래 결과는 기록된 환경과 기본 설정에서의 시뮬레이션 측정이다.

## 고정 소스와 완료 범위

실행 지문은 Python 9개와 `config/extension.toml` 1개다. `matrix8-seq28-source-freeze.json` SHA-256은 `a2f295ca07dcdb409af9ed7a5bf109ac954e1c2bd200205438c75e97ed8ccb01`이다. 해당 기록은 helper 4개와 별도 MCP bridge 2개의 지문도 보존한다. scene 지문은 `93c265…`, acceptance checker는 `1e2ddd…`, viewport bridge는 `eb3e9b…`다.

- **12/12 accepted:** `final-default-acceptance.json`, SHA-256 `c1e1087ed61461701e47e0f9d3de74b3a0c052d1d008174cf96754b71ca10b30`. 서로 다른 기본 작업 12종 모두 `succeeded`이며 최종 source에 결합된다. 과거 소스나 inertia 진단 variant의 성공은 포함하지 않는다.
- **기본 설정 감사 PASS:** `final-default-configuration-audit.json`, SHA-256 `2dd4c1e5ddcfd1179043cf5d8035d532a9ec1b3227692a8d01cf2a15038f60d1`. 12/12 입력, 누락·issue·설정 제외 필드 없음.
- **최신 정적 검사:** `workcell-full-quality-literal-ui-text-20260907.log`의 전체 gate PASS, **1776 passed / 16 skipped / 68.66 s / exit 0**. log SHA-256은 `eb4db696b7ba71c9618a6f4dd7d874115b5c870a472c7721a0308023439eac06`이다. focused Workcell **564**, viewport/UI **48**에 더해 MCP literal-text 경계 **78**개가 통과했으며, 해당 경계와 기존 Extension module의 합계는 **83**개다. 정적 통과는 실제 UI·원격 배포 증거를 대신하지 않는다. freeze28에 들어 있는 이전 1698/16 gate는 당시 실행 source의 과거 기록이다.

원본 evidence campaign은 `workcell-tasks-20260905`, 실행 run은 `matrix8-r28`, `matrix8-r29`, `matrix8-r30`이다. 아래 파일명과 지문으로 부모 작업의 보존된 기록을 찾는다. package에는 사용자 절대 경로·원본 로그·private 환경 설정을 포함하지 않는다.

## 기본 작업 12종의 실제 결과

모두 TaskSession API로 Spawn·실행·Stop·Cleanup했다. 표의 수치는 실제 결과를 반올림한 대표 측정값이며 acceptance threshold를 새로 정의하지 않는다. 사진은 완성된 robot/fixture와 전후 상태를 확인하고, 접촉·이동·정착 판정은 별도 물리 trace와 native/tensor 측정으로 확인했다.

| 작업 | 로봇 | 실제 성공 측정 | 독립 검토 |
|---|---|---|---|
| `press_button` | Panda | 누름 24.673 mm, release 후 복귀 변위 0 | R28 |
| `pull_drawer` | Panda | release·정착 후 최종 변위 120.109975 mm | R29 |
| `turn_lever` | Panda | 회전 0.681009 rad, release·정착 | R29 |
| `turn_valve` | Panda | 회전 1.191762 rad, release·정착 | R29 |
| `open_hatch` | Panda | 회전 0.793294 rad, 중력 하에서 잡은 채 유지 | R29 |
| `insert_peg` | Panda | 삽입 40.000 mm, 반경 오차 0.270 mm, release·정착 | R28 |
| `wipe_panel` | Panda | 3–7 N 접촉 gate의 9/9 격자, 전체 peak 12.201 N | R28 |
| `spring_probe` | Panda | 두 하중으로 79.367 N/m, release 후 복귀 변위 0 | R28 |
| `obstacle_brake` | Jetbot | 접근 0.640962 m, 제동 1.499 mm, 정지 거리 센서값 0.417510 m | R30 |
| `wall_follow` | Jetbot | 주행 1.175126 m, 벽 추종 coverage 1.0 | R30 |
| `tow_cart` | Jetbot | 카트 도착 오차 23.518 mm, hitch endpoint 오차 2.623 µm | R30 |
| `inspect_clearance` | Jetbot | 세 방향 측정 폭 최솟값 0.699842 m, 요구 폭 0.240 m, passable | R30 |

R28/R29/R30은 `acceptance-final-source-review/r28-default-physical-review-root-delegate.json`, `r29-default-physical-review-root-delegate.json`, `r30-default-physical-review-root-delegate.json`이다. 모두 PASS이며 SHA-256은 각각 다음과 같다.

- R28: `e7aab500c4053e9c958e9db25515a0a0f917d30a2d9aed03199b80e3c664cae3`
- R29: `baf740a9982ea80f77e1cf9f3ba01fcd4c1d5f75468bafedae8e422f46ce63e6`
- R30: `89cb17d4be5e002c63efbb4dfa02be0c6d40ea3748100ce1658a2fedbb11c8db`

각 보고서는 해당 `matrix8-rNN-<task>-terminal.json`, 연속 물리 trace, native log byte 구간, 설정·소스 지문과 Cleanup 비교를 연결한다. 부모가 전후 PNG **24장**을 실제 확인했으며 근거는 `matrix8-r28-root-visual-review.json` / `matrix8-r29-root-visual-review.json` / `matrix8-r30-root-visual-review.json`이다. 이것은 12종 버튼을 모두 UI로 눌렀다는 주장이 아니다.

각 작업 Cleanup의 비소유 객체 비교와 source/config 감사는 일치했다. 12종 물리 구간 합계는 **WARN 2 / ERROR 0 / 관성·collider fallback signature 0**이다. WARN 2는 peg 구간의 muted USD diagnostics 알림이며 세부 경고 내용을 추정하지 않는다. 시작·캡처 구간의 경고와 예상 오류는 이 수치에서 분리한다.

## 환경과 MCP 캡처 회귀

기본 12종의 실행 환경은 source-freeze/checkpoint에 결합된 동일 Isaac 프로세스의 `matrix8-seq28-checkpoint.json`, `matrix8-seq28-startup-stdout-snapshot.log`, `matrix8-seq28-native-log-snapshot.log`에서 확인했다. 새 host probe나 package 경로만으로 추정한 환경 정보가 아니다. 이후 새 프로세스 복구를 기본 12종 재실행이나 다른 환경의 호환성 검증으로 취급하지 않는다.

| 항목 | 실제 기록 |
|---|---|
| App / Kit | Isaac Sim Full `6.0.0-rc.59`; Kit `110.1.1+production.305458.6312fa25.gl` |
| OpenUSD / Python | `25.11` / Kit Python `3.12` |
| PhysX / UI | `110.1.11` / `omni.ui 3.1.3` |
| Lula / motion generation | `4.1.2` / `8.2.8` |
| OS | Windows 11 Pro 25H2, build 26200; 기록된 kernel `10.0.26100.9168` |
| GPU / driver | NVIDIA GeForce RTX 4070, 표시 메모리 12010 MB, driver `591.86`, Vulkan |

실제 로드된 optional Schema UI `0.3.4`의 알려진 SDK/AST를 확인했다. 보이는 Inspector refresh가 0→1, 기록된 main thread에서 실행, refresh error 0으로 기록됐다. 다른 환경에서는 **해당 UI가 로드된 경우에만** exact SDK와 main-thread 동작을 확인한다. 미로드는 실제 상태로 기록하며 강제 enable하지 않고, unknown 구현을 강제 disable로 우회하지 않는다.

별도 MCP 캡처 회귀 4개는 PASS다: 현재 camera 명시, camera 생략, 1280×720 native 영상의 **CPU LANCZOS 640×360 resize**, 비현재 camera의 명시적 거절. 성공 PNG 3장을 실제 확인했고 authored layer·비소유 prim·camera·해상도/scale·render product가 각 요청 전후 동일하며 신규 Replicator 작업 없이 capture/writer가 닫혔다. 거절은 이미지 성공이 아닌 negative contract PASS다. MCP retry에서 남은 **예상 HTTP 500/ERROR 3건**을 보존했고 예상 외 오류와 구분했다. seq27 실패 증거도 삭제하지 않았다.

근거: `matrix8-seq28-root-capture-review.json`, SHA-256 `477e40e8e31e89c5b7699229beac5e40cfb13bbf6894c6a50d131fbea91d4a1f`; `matrix8-seq28-capture-native-log-review.json` 및 checkpoint. 이 수정은 active camera capture와 출력 resize에 한정된다. 전역 headless Replicator 복원이나 Workcell 물리 성공을 보증하지 않는다. UI getter/viewport bridge는 **Workcell ZIP과 dependency에 포함하지 않는** 검증 기반시설이다.

외부 MCP 자동화에는 SDK 1.29.1의 JSON 사전 파싱을 피하는 `text: str = ""` 경로를 추가했다. `extension_ui_invoke`와 `extension_ui_run_and_wait`의 nonempty text는 `action="type"`에서 value를 생략하고 사용한다. 기존 선택·빈 문자열 동작을 유지하며 충돌은 client 호출 전에 거절한다. 실제 FastMCP 경계 78개를 통과했고 실제 UI의 raw 문자열·끝 개행을 포함한 JSON 의미·resolved 설정을 확인했다. 변경은 MCP host의 별도 4파일이며 Workcell ZIP/dependency 밖이다. 이 경로를 사용하려면 해당 schema가 로드된 새 MCP host가 필요하고 Kit bridge 수정·reload는 필요 없다.

## UI·Bind·Export와 최종 정리

| 항목 | 실제 결과 |
|---|---|
| UI catalog·대표 Jetbot | catalog31 선택지 12개와 목록32 일치; seq32 `wall_follow` UI 실행·Stop·Cleanup PASS |
| Franka 실행 중 Stop | seq34 기본 `wipe_panel` 실제 Stop 뒤 60 cancelled PLAY physics frames, 제어 시간·명령 고정과 observer/view 종료 PASS |
| retained station | B35 버튼·서랍 공존, 설정 선택 roundtrip, 버튼만 Cleanup한 뒤 서랍 보존·정리 PASS |
| 외부 Bind | C35의 외부 `press_button` Bind를 유지한 C37 전체 물리 실행 `succeeded`; 19.466668 sim seconds |
| 실제 Export | C38 실제 UI 클릭으로 JSON 1개 생성; contemporaneous 전체 snapshot·설정·결과·runtime source 및 작성 상태 일치 |
| bound Cleanup·최종 정리 | Cleanup 직전 외부 로봇·fixture·joint 보존; 별도 테스트 owner 삭제 뒤 session 3개 empty·task roots 없음·리소스 종료 PASS |
| pending-start 취소 | 자연 관측 1회 `not_observed`, trace truncated; 취소 성공으로 계산하지 않음 |

Jetbot UI32는 451 callbacks에서 1.175265 m·coverage 1.0·0.5초 정착, native WARN/ERROR 0, 비소유 prim 24개와 Cleanup 보존을 확인했다. `seq32-jetbot-ui-parent-delegate-review.json` SHA `40b2716b57592c0784323ec8c1844176d2f48b21af5276f616feb4cea3226b88`, `matrix8-seq32-root-visual-review.json` SHA `38e571bebc38bcac2968b44c468adb3f3db4b0180b8f6f00eb71bb386e944b2b`에 실제 UI·전후·빈 장면 근거가 결합된다.

Franka Stop34는 46 running frames 뒤 60 cancelled PLAY frames(약 1초)를 관측했다. 팔 최대 변화 **0.000806808 rad**, 손가락 **0.000268155 m**, base **0 m**이며 제어 시간·phase·명령은 고정됐다. Stop은 제어 종료이며 물리 자세 고정이 아니다. 정상 update에서 observer/view가 callback 밖에서 닫혔고 Cleanup·native WARN0/ERROR0을 확인했다. 근거는 `seq34-a-stop-parent-delegate-review.json` SHA `7b8196c84597e3ee90ebd69114ccfa512cdfba558c7e082d6108560a3ac78bc9`다.

B35는 기본 버튼 origin0과 서랍 origin4를 실제 UI로 함께 배치하고 선택을 왕복해 설정·identity가 유지됨을 확인했다. 버튼만 정리한 뒤 서랍 authored scope·외부 객체·session·viewport가 같았고 서랍도 정상 정리했다. `matrix8-r35-extras-b-verdict.json` SHA `6ffb580a22e8345f18b4f02bb1520a51147c89898cadc50689f2283e4714eb38`, 부모의 실제 두 station/UI/남은 서랍 검토 `matrix8-seq35-root-B-visual-review.json` SHA `7c70ab5616ccf793cd173bc8ad77dec8d861498b8ca3d878599e4e66a7938344`가 근거다.

외부 버튼 C37은 C35에서 실제 Bind한 준비된 로봇·fixture와 전체 설정을 그대로 사용했다. `mode=bind`, **1168 callbacks**에서 native/tensor 자세 대조 1168 일치·불일치 0, 누름 **24.673119 mm**, 해제 후 복귀 변위 **0 m**, 최대 접촉력 **1.969220 N**, native **WARN0/ERROR0**, motion checker issues 없음으로 succeeded했다. `matrix8-r37-bind-press_button-terminal.json` SHA `d5f42a09e9d84f621cc7eb68fb7fe8f5f4b54699f50d9f1296e043eea85a60f0`, `matrix8-r35-extras-c-resume37-motion-check.json` SHA `26c68264b1a9c0446c0b5e18d52a088b9ecbb2d397bd364d874e91c5d8f56bd4`가 물리 근거다. 부모가 실행 전 STOP·완료 후 PAUSE의 실제 PNG를 확인한 `matrix8-seq37-root-C-visual-review.json` SHA `284a0ddb94d523f0449a353e0b8bbb2e463cfd7905aa71e6fb6f97dd4a6bd754`도 결합한다.

C38의 실제 Export는 JSON **1개 / 6,912 bytes**, SHA `0818224818ade71778f97a6905ffc66679996e69537ae954d5cfc43a35ac2f7c`를 생성했다. 당시 전체 snapshot과 일치했고 task/state/mode/configuration/result/error/runtime source·작성 상태 보존을 포함한 11개 검사를 통과했다. 이어 실제 bound Cleanup은 별도 diagnostic root만 제거하고 **직전의 외부 로봇·fixture·joint 12개·공유 객체·sentinel**을 정확히 보존했다. 그 확인 뒤 별도 테스트 owner의 외부 장치만 제거했다. 두 단계의 실제 PNG와 STOP 상태 전체 비교는 `matrix8-seq38-root-visual-review.json` SHA `d3e6ac78c889e03f18eb08ed13d74df55e02bee7d2f15358097c05964427ef94`에 결합된다. 이 과정에서 C 물리 실행을 반복하지 않았다.

최종 `matrix8-seq38-checkpoint.json` SHA `1a9ed1aae80853602f785e5c46e19e57f8ca4e6178908682f2eb4219ef50c282`에서 STOP·native idle, session **3개 모두 empty**, 알려진 task/외부 roots 없음, 작업 **19개 종료**, sampler·observer·capture·writer·native log hook 종료와 shared/sentinel 보존을 확인했다. 최종 독립 감사 `seq38-extras-parent-delegate-review.json` SHA `3884f585f2a3874a48a9fe9da404964dcc3ae97a87bbad01ae9bee9ffe614c42`는 필수 추가 검증 완료, source20·indexed evidence220 지문 및 immutable checkpoint/result/readback의 일치를 확인한다. 기본12/API·catalog31·Jetbot32·Stop34·B35는 원래 실행 증거를 계승한다.

**캡처와 관측 한계:** C의 전후·외부 보존·최종 빈 장면은 STOP 또는 PAUSE에서 정상 update 후 root/session/foreign/viewport 전체가 같았다. 반면 A34의 PLAY 중 캡처는 소유 물체의 물리 값 57개가 달라 전체 root equality에 실패했으며 전역 비작성 캡처 PASS로 바꾸지 않는다. 명시적 Frame에 따른 카메라 변경은 즉시 캡처/Cleanup 보존 비교와 구분한다. RenderProduct identity 속성은 보존했으나 `viewPickingId`의 native SDK 대응 비교는 검사한 SDK에서 값을 얻을 수 없어 미검증이다. pending-start 미관측과 과거 진단 실패의 원본은 로컬 감사에 보존한다.

패키지 문서는 이 로컬 결과로 고정한다. ZIP 옆 release manifest가 ZIP SHA와 파일 지문을 결합하며, 소개 미디어·동일 TwinX 작업의 실제 등록/profile별 배포/browser/cleanup 결과는 별도 기록에 남긴다. 게시한 ZIP 문서에 이후 결과를 소급 삽입하지 않는다.

## 해석 한계

소유 Franka Spawn의 관성은 collider 형상에서 계산한 근사치이며 실측 Panda calibration이 아니다. 질량·COM·제어 이득과 기준을 유지했고 외부 Bind의 초기 상태를 변경하는 근거로 사용하지 않는다. `open_hatch`는 중력 하에서 **그리퍼로 잡은 유지**만 검증했으며 놓아도 열린 상태 유지가 아니다. 닦기는 접촉 coverage이지 오염 제거 성능이 아니고, 폭 검사는 ray/pose 기반 시뮬레이션 판단이다.

로컬 검증은 Windows의 위 SDK·두 robot·기본 fixture와 설정에 한정된다. Linux, 다른 SDK·GPU·로봇, 실제 하드웨어 및 TwinX profile 지원은 여기서 선언하지 않는다. 이미 생성된 TwinX 작업이 exact artifact로 profile별 실제 load/UI/대표 physical task·배포 페이지·정리까지 검증한 결과를 별도 기록해야 한다. 원본 로그와 private 경로는 부모의 로컬 evidence에만 보존한다.
