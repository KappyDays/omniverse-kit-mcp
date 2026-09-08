# Robot Workcell Tasks 0.1.3 — 검증 기록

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
