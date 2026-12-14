# Robot Workcell Tasks

생성한 workflow와 함께 배포할 때는 [런타임 배포 안내](DISTRIBUTION.md)를 따르세요.
`omniverse-kit-workflow dependency --for-extension <생성한-extension> --output-dir <절대-출력-폴더>`는
요구된 정확한 버전을 새 폴더에 내보내며 기존 provider를 교체하거나 앱에서 활성화하지 않습니다.
설치한 wheel에서 생성·내보내기·ZIP 재배치한 provider와 workflow의 Isaac 제동 검증도
통과했습니다. 배포 검증 근거 (로컬 `../../docs/artifacts/workflow-extension-2026-11-07/workcell-provider/validation-summary.json`)는
실제 import 경로, 물리 측정, Export, 원상복구 범위를 기록하며 12종 전체의 새 검증을 뜻하지 않습니다.

Isaac Sim용 독립 Extension `omni.mycompany.workcell_tasks` **0.6.0**입니다. 실제 NVIDIA Franka Panda와 Jetbot으로 제조·물류·실내 작업 12종을 Stage에 배치하고, 접촉·이동·정착 측정 결과를 재사용합니다. 기존 robot_tasks와 conveyor_loop의 작업은 포함하지 않습니다.

0.6.0은 기존 에셋을 Bind하는 설정에 선택적 `placement_checks`를 추가합니다.
Check Setup, Bind, Start에서 현재 USD 경계를 읽고, Start의 비동기 준비 후에도
제어기 초기화 전에 다시 검사합니다. 실패하면 로봇 명령을 시작하지 않으며
결과 Export의 `placement_preflight`에 조건·측정·실패 원인을 남깁니다.
이 검사는 정적 경계의 간격·영역 포함·바닥 높이를 확인하며, 실제 접촉이나
이동 중 충돌 회피를 보증하지 않습니다. 설정 방법과 검증 범위는
[배치 조건](../../docs/references/workflow-extension-creation.md#placement-requirements-before-start)을 참조하세요.

0.5.0의 **Stage binding**은 선택한 로봇·fixture 경로를 설정 초안에 넣습니다. 경로를 직접 타이핑하지 않아도 되며 선택만으로 Stage·로봇 제어·TaskSession을 변경하지 않습니다. 실제 선택·저장/불러오기·Jetbot Bind/제동·Export와 화면 수정 검사는 통과했습니다. 종료 전 검증용 임시 Stage의 카메라 자세 복원은 실패했으므로 전체 native 검증을 통과로 표기하지 않습니다. 0.5.0 근거와 한계 (로컬 `../../docs/artifacts/workflow-extension-2026-11-07/workcell-binding/validation-summary.json`).

하단 설정 영역은 한 번에 하나만 펼쳐집니다. 다른 영역을 열어도 설정 값은 유지되며, 기본 창 크기에서 Bind·저장·Export 버튼이 창 밖으로 밀리지 않도록 합니다.

반복 검증에는 [Workcell 검증 어댑터](../../docs/references/workflow-extension-creation.md#reusable-workcell-acceptance)를 사용할 수 있습니다. 원본 또는 생성한 패널의 실제 UI를 통해 설정 저장·로드, 실행, 결과 Export와 정리를 수행하고, 측정값·파일·화면 검토를 함께 요구합니다. 별도 컨트롤러나 앱 실행기를 만들지 않으며 모든 작업의 물리 성공을 미리 보장하지 않습니다.

이 어댑터의 원본 Spawn·생성 Bind 제동 검증은 카메라 복원까지 각각 4단계를 통과했습니다. 이는 위 Stage binding 기록과 구분되는 후속 검증입니다. 측정값과 한계 (로컬 `../../docs/artifacts/workflow-extension-2026-11-07/workcell-runner/validation-summary.json`).

0.4.0은 **Check Setup**으로 실행 전 조건을 읽기 전용 검사합니다. 현재 설정·STOP 상태·기존 작업 소유권·Inspector 준비 상태와 Bind 구조 또는 데모 배치 간격·보수적 reach를 기존 검사로 확인합니다. 세션·구독·USD 데이터를 만들거나 에셋을 불러오지 않습니다. Isaac 6.2에서 실제 UI 검사 30개와 외부 Jetbot Bind·제동·Cleanup 회귀 검증을 통과했습니다. 결과는 검사 시점의 정적 snapshot이며 물리 성공을 보장하지 않습니다. 0.4.0 근거와 한계 (로컬 `../../docs/artifacts/workflow-extension-2026-11-07/workcell-preflight/validation-summary.json`)를 참조하세요.

0.3.0은 저장한 Task setup에서 전용 창과 초기 설정을 가진 extension을 생성할 수 있도록 패널 구성을 지원합니다. [workcell 생성 절차](../../docs/references/workflow-extension-creation.md#turn-a-robot-setup-into-a-workflow-extension)를 따르세요. 생성한 창과 원본 창은 같은 실행 엔진·소유권 검사를 공유하며 물리 제어기와 성공 판정은 바꾸지 않았습니다. 생성한 Jetbot 제동 창의 실제 UI·물리 실행·저장·reload·Cleanup은 Isaac 6.2에서 통과했습니다. 12종 전체의 새 검증을 뜻하지 않으며, 카메라 표시 문제의 기존 우회 순서는 여전히 필요합니다.

0.2.0은 편집한 작업 설정을 파일로 저장하고 다시 불러오는 **Task setup**과 검토한 Schema UI 0.4.1의 Inspector 호환 보완을 추가합니다. 물리 제어기와 성공 판정은 변경하지 않았습니다. 아래 0.1.x 물리 결과와 이번 설정 기능의 검증 범위는 [VALIDATION.md](VALIDATION.md)에서 구분합니다.

**0.2.0 / Isaac 6.2의 남은 문제:** 설정 재사용과 대표 Jetbot 제동 실행은 통과했지만, Kit 카메라 표시용 메시가 로봇을 가리고 세션 레이어에 추가한 데이터 때문에 Cleanup이 거절됐습니다. 최종 화면·정상 Cleanup 검증은 미완료이며 전체 6.2 호환성 통과로 해석하지 않습니다.

**검증 범위:** 기본 12종의 API 물리 실행, UI 선택지 12개, 대표 Jetbot 실행, Franka 실행 중 Stop, 여러 station의 선택적 Cleanup, 준비된 외부 버튼의 실제 Bind·물리 실행·Export·최종 정리를 확인했습니다. 대표 UI·Bind 사례를 12종 전체의 UI·외부 로봇 호환성으로 확대하지 않습니다. 측정값과 관측 한계는 [VALIDATION.md](VALIDATION.md)에 있습니다.

위 물리 결과는 0.1.0에서 수집했습니다. 0.1.1은 동일한 Inspector 메서드 구현을 가진 Schema UI 0.3.5의 호환성 검사를 추가했고, 0.1.2는 그 과정에서 잘못 제한한 Kit 메타데이터 객체 접근을 수정했습니다. 0.1.3은 Export의 버전이 패키지와 일치하도록 TOML에서 읽습니다. 작업 제어·fixture·측정 동작은 그대로이며, `compat.py`와 버전 읽기만 수정한 `runtime.py` 외 Python 7개는 원본과 같습니다. 원격 profile별 실제 실행 결과는 별도 배포 기록에서 확인합니다.

## 작업 12종

| 작업 ID | 기본 로봇 | 용도와 측정 결과 |
|---|---|---|
| `press_button` | Panda | 설비 버튼 누르기·놓기: 접촉, 이동량, 스프링 복귀 |
| `pull_drawer` | Panda | 부품 서랍 열기: 손잡이 파지, 직선 이동량, 해제 후 정착 |
| `turn_lever` | Panda | 레버 전환: 힌지 회전각, 해제 후 유지·정착 |
| `turn_valve` | Panda | 밸브 개도 설정: 스핀들 목표 각도와 정착 |
| `open_hatch` | Panda | 점검 해치 들기: 중력 부하 아래 잡은 상태의 각도 유지 |
| `insert_peg` | Panda | 위치 결정 핀 삽입: 중심 정렬, 실제 깊이, 해제 후 안정 |
| `wipe_panel` | Panda | 표면 접촉 닦기: 격자별 실제 접촉력·위치·접촉 시간 |
| `spring_probe` | Panda | 스프링 강성 측정: 두 하중·변위의 차이와 복귀 |
| `obstacle_brake` | Jetbot | 장애물 앞 제동: 거리 변화, 제동 거리, 정지 여유 |
| `wall_follow` | Jetbot | 벽 간격 유지 주행: 측면 거리 유지 비율과 실제 주행 거리 |
| `tow_cart` | Jetbot | 자재 카트 견인: 물리 히치, 카트 도착 위치·기울기 |
| `inspect_clearance` | Jetbot | 통로 폭 검사: 세 방향의 양측 레이 거리와 통과 가능 폭 |

## 설치와 첫 실행

1. Extension 폴더를 풀고 그 상위 폴더를 Isaac Sim Extension Manager의 검색 경로에 추가합니다. 저장소에서 사용할 때는 `kkr-extensions`입니다. **Robot Workcell Tasks**를 활성화하면 패널이 열립니다.
2. **Z-up, metresPerUnit=1**인 작업용 Stage를 준비하고 타임라인을 **STOP**합니다. 활성화만으로 기존 Stage를 교체하거나 작업을 배치하지 않습니다.
3. 작업을 선택하고 설정 JSON에 기본값 `{}`를 둔 다음 **Spawn / Bind**를 누릅니다. `ready`가 될 때까지 기다립니다. 기본 데모는 실제 로봇과 계측용 fixture를 배치합니다.
4. **Frame Scene**으로 전체 장면을 확인한 뒤 타임라인을 **PLAY**하고 **Start**를 누릅니다. 상태와 측정 결과를 확인합니다. 로봇의 준비 자세는 물리 초기화가 끝난 PLAY 상태에서 확인합니다.
5. 완료된 결과를 보관하려면 **Export result**를 펼쳐 출력 폴더를 지정하고 **Export Result**를 누릅니다. 현재 선택한 작업의 snapshot을 `<task_id>-<timestamp>.json`으로 새로 저장하며 화면에 저장 경로를 표시합니다. 결과 파일을 확인한 뒤 정리합니다.
6. 중단할 때 **Stop Task**를 누릅니다. 이 버튼은 작업의 제어 명령을 끝내며, 타임라인 정지는 별도입니다. **STOP → Cleanup**으로 선택한 세션 소유의 작업 루트를 제거합니다. 다시 실행하려면 **STOP → Cleanup → Spawn / Bind → PLAY → Start** 순서를 따릅니다.

JSON에는 성공 여부뿐 아니라 설정과 실제 측정 evidence가 들어갑니다. `succeeded` 상태와 접촉·이동·정착 결과를 함께 확인하세요. 로드 실패, 센서 부재, 시간 초과, 불가능한 IK는 실패로 표시합니다. 결과 Export는 USD Stage 저장 기능이 아닙니다.

기본 `wipe_panel`의 실제 UI Stop 뒤 PLAY 상태의 물리 60 frames에서 제어 시간·명령 고정과 제어 리소스 종료를 확인했습니다. 팔 관절 최대 변화는 0.000807 rad, 손가락은 0.000268 m였으므로 Stop을 물리 자세 고정으로 해석하지 않습니다. 해당 구간 native WARN/ERROR는 0/0이고 Cleanup의 외부 객체 보존도 확인했습니다. 관측 범위와 캡처 한계는 [VALIDATION.md](VALIDATION.md)에 있습니다.

## 작업 설정 저장과 재사용

실행 전에 **Check Setup**을 누르면 결과 영역이 **SETUP CHECK - NOT EXECUTION**으로 바뀝니다. 첫 차단 원인과 통과한 검사, 확인하지 않은 범위를 표시합니다. 잘못된 설정을 자동 수정하지 않으며 설정을 편집하면 **SETTINGS CHANGED**가 표시됩니다. Stage를 바꾼 뒤에도 다시 검사하세요. 검사는 그 시점의 정적 조건일 뿐 에셋 다운로드·작성 권한·컨트롤러/관절 초기화·물리 성공을 보장하지 않습니다. **Spawn / Bind**는 현재 조건을 다시 검사하며, 기존 실행 결과 Export는 검사 결과로 대체되지 않습니다.

1. 작업을 선택하고 **Configuration JSON**을 편집합니다. **Task setup**을 펼치고, 이미 있는 폴더 안의 새 `.json` 파일 절대 경로를 입력한 뒤 **Save Setup**을 누릅니다.
2. 저장 파일에는 작업 ID와 기본값까지 확장한 설정이 들어갑니다. 편집 중인 설정을 저장하므로 기존 station이 사용한 설정이나 실행 결과와 다를 수 있습니다. 기존 파일은 덮어쓰지 않습니다.
3. 이후 같은 경로를 입력하고 **Load Setup**을 누르면 파일의 작업을 선택하고 설정을 채웁니다. 해당 작업의 station이 남아 있으면 먼저 **STOP → Cleanup**을 수행합니다. 다른 작업 실행 중에도 불러오기를 거절합니다.
4. 경로·origin·목표를 검토하고 **Spawn / Bind → PLAY → Start**를 명시적으로 실행합니다. 불러오기만으로 Stage를 바꾸거나 로봇을 실행하지 않습니다. Bind 경로는 새 Stage에도 같은 로봇·fixture 조건이 있어야 합니다.

설정 파일은 실행 결과 Export나 USD Stage 파일과 별도입니다. 결과·성공 상태·센서 측정은 복원하지 않습니다. 잘못된 작업 ID·설정·파일 형식·중복 JSON 키·256 KiB 초과 파일은 거절하며, 불러오기 검사가 실패하면 선택과 편집한 설정을 유지합니다. 파일에는 로봇 USD 자산을 포함하지 않습니다.

## 여러 작업 배치와 기존 환경 연결

작업 종류별 station을 남겨 두고 선택 목록에서 돌아갈 수 있습니다. 서로 다른 작업을 배치할 때는 `origin`을 옮겨 간격을 확보합니다. 실제 UI 검증에서는 기본 버튼과 서랍을 4 m 떨어뜨려 배치하고, 선택을 왕복해 설정이 유지됨을 확인했습니다. 버튼만 Cleanup한 뒤 서랍과 외부 객체가 유지됐고 서랍도 정상 정리했습니다.

```json
{"origin": [6.0, 0.0, 0.0]}
```

팔 장치는 약 3 m, 긴 이동 로봇 통로는 최소 5 m 간격을 기준으로 배치하되 실제 장치 크기를 확인하세요. 기존 작업의 보호 범위와 겹치면 Spawn을 거절합니다. 여러 station을 보존해도 실행은 한 번에 한 작업입니다. 같은 로봇을 제어하는 다른 Extension의 실행도 먼저 끝내야 합니다. 공용 Grid·Physics 보조 루트는 다른 작업이 사용할 수 있어 개별 Cleanup에서 제거하지 않습니다.

기존 로봇·장치를 연결하려면 `robot_path`, `fixture_paths`와 작업에 맞는 접촉점·축·목표를 설정하고 **Spawn / Bind**를 누릅니다. 예를 들어 `press_button`의 설정은 다음과 같습니다.

**Stage binding**을 펼치면 기존 경로를 다음 순서로 입력할 수 있습니다.

1. Stage 트리에서 articulation root 하나를 포함한 로봇 하위 트리를 하나 선택하고 **Use Selected Robot**을 누릅니다. 여러 로봇을 포함한 부모나 일반 mesh는 거절합니다. 조상 경로를 자동으로 추측하지 않습니다.
2. 각 fixture의 rigid-body root를 하나씩 선택하고 **Append Fixture**를 누릅니다. 추가한 순서가 `fixture_paths`의 순서입니다. `insert_peg`는 peg → socket, `inspect_clearance`는 첫 번째 벽 → 두 번째 벽 순서이며 나머지 작업은 한 fixture를 받습니다. 물리 역할·작업 좌표·joint 설정은 사용자가 검토해야 합니다.
3. 잘못 추가했다면 **Remove Last Fixture**로 마지막 경로만 제거합니다. **Clear Binding**은 로봇·fixture 경로만 제거해 데모 설정으로 돌아가며 origin·속도·다른 값은 보존합니다. 로봇 교체도 기존 fixture를 보존하며 경로가 겹치면 거절합니다.
4. **Check Setup**으로 현재 Stage 조건을 확인하고 STOP에서 **Spawn / Bind**, PLAY에서 **Start**를 명시적으로 실행합니다. 이미 보존된 station의 초안을 바꾸려면 먼저 Cleanup해야 합니다. 설정 파일 Save/Load와 생성한 workflow 창에서도 같은 기능을 사용합니다.

선택 도우미는 경로와 기본 구조만 확인합니다. 실제 접촉 보고·joint·collider·소유권 조건은 기존 Check Setup과 Bind가 다시 검사하며, 어떤 값을 자동 수리하지 않습니다. 오류가 있으면 JSON 초안과 Stage 모두 그대로 유지합니다.

```json
{
  "robot_path": "/World/Panda",
  "fixture_paths": ["/World/TestButton/Plunger"],
  "contact_point": [0.48, 0.0, 0.25],
  "mechanism_axis": [0.0, 0.0, -1.0],
  "travel": 0.025
}
```

Bind 전에 로봇 아래 **모든 rigid body**와 각 fixture의 rigid-body root에 `PhysxContactReportAPI`를 적용하고 `physxContactReport:threshold=0`을 설정해야 합니다. 위 버튼 예에서는 `/World/TestButton/Plunger`의 `workcell:joint` relationship이 그 fixture에 연결된 활성 `UsdPhysics.PrismaticJoint`를 가리켜야 합니다. 다른 기구형 작업도 해당 작업의 활성 수동 joint를 연결해야 합니다. 버튼·스프링 시험의 linear drive stiffness는 `TaskConfig.spring_stiffness`와 상대오차 1% 이내로 같아야 하며 기본값은 **80 N/m**입니다. 이 메타데이터와 물리 조건을 먼저 준비해야 Bind 검사를 통과합니다.

이는 경로·장치 조건이 맞을 때 사용하는 구성 예입니다. Prim 경로는 서로 겹치지 않는 `/World` 하위여야 하고, 실제 rigid body·collider·joint·접촉 보고 설정이 필요합니다. 설정 검사가 실패하면 다른 물체로 대체하지 않습니다. Bind Cleanup은 전달한 로봇·fixture를 삭제하지 않으며, 이미 발생한 물리 이동을 원상복구하지도 않습니다. 실제 외부 버튼 검증에서는 1,168개 물리 callback으로 누름 24.673119 mm와 해제 후 복귀를 확인하고 결과를 JSON으로 Export했습니다. 이어 Cleanup 직전의 외부 로봇·fixture·joint가 보존됨을 확인했습니다. 작업용 Stage 사본에서 위치와 제어 조건을 확인하세요. 제공하는 제어기는 Franka IK와 Jetbot 차동 주행이며 임의 로봇의 자동 호환을 뜻하지 않습니다.

Cleanup은 소유 토큰이 일치하는 로컬 작성 레이어 한 곳에서만 수행합니다. 다른 레이어가 작업 루트에 내용을 추가했거나 작성 레이어가 읽기 전용이면 삭제 전에 거절합니다. 추가 내용을 확인해 정리한 뒤 다시 시도하세요. 자산 로딩·스트리밍 중에는 Spawn/Bind와 Cleanup을 거절합니다. Stop으로 Spawn을 취소해도 네이티브 로딩은 즉시 끝나지 않을 수 있으므로 로딩 종료를 기다려야 합니다.

Isaac 6.2에서는 **Spawn 전에** 뷰포트 **Show > Cameras**를 끄면 카메라 가이드가 Jetbot을 가리거나 Cleanup을 막는 문제를 피할 수 있습니다. 이 순서의 실제 Spawn·Cleanup·표시 복원은 작업 루트와 가이드가 남지 않음을 확인했습니다. 표시 설정은 확장이 자동 변경하지 않습니다.

이미 가이드가 만들어졌다면 STOP 상태에서 Cameras를 끄고 Cleanup을 다시 실행하세요. 0.2.1은 Kit가 남긴 세션 레이어의 빈 상위 `over`와 Camera의 `kind=component`만 식별해 **그대로 보존**하고 소유 작성 레이어를 정리합니다. 이때 경로는 정의되지 않은 메타데이터로 남지만 작업 로봇·fixture·카메라는 제거됩니다. 다음 Spawn에는 새 소유 ID와 경로를 배정해 이 메타데이터를 채택하지 않습니다. 속성·관계·참조·추가 자식 등 다른 내용이 있으면 계속 거절합니다. **이 복구 경로에서는 표시를 다시 켤 때 Kit가 정의되지 않은 가이드 참조를 재생성하는 제한이 남습니다.** 검증 화면에 나타나지는 않았지만 완전한 가이드 정리 통과로 보고하지 않습니다. 같은 Stage에서는 표시를 끈 채 유지하고, 다음 새 작업에서는 Spawn 전에 끄는 순서를 사용하세요. 자세한 구분은 `VALIDATION.md`에 있습니다.

## 설정과 물리 동작의 조건

위치 설정은 `origin` 기준 미터, 회전은 라디안, quaternion은 **wxyz** 순서입니다. 작업별 기본값과 허용 범위는 `catalog.py`의 `TaskConfig`가 검사합니다.

| 설정 | 의미와 기본 조건 |
|---|---|
| `tool_frame_offset` | Franka `right_gripper`에서 실제 작업 기준점까지의 오프셋. 접촉 작업 `[0,0,0.012279112]`, 핀 삽입 `[0,0,0.03]` m. IK와 관측에 같은 변환 적용 |
| `grasp_width`, `grip_extra_closure` | 닫기 명령은 두 값의 차이. 추가 닫기는 해치·핀에서 0.006 m, 나머지 0. 허용 0–0.012 m, 최종 전체 개구 폭 최소 0.002 m. 힘 제어값은 아님 |
| `settle_speed` | 선형 변화율(m/s)과 각 변화율(rad/s) 각각에 적용하는 수치 제한. solver 잔여 속도가 0이라는 뜻은 아님 |
| `wipe_force_target`, `wipe_force_band` | 기본 접촉 하중 크기 5±2 N. 허용 힘 밖에서는 수평 이동과 격자 방문 판정을 멈춤 |
| `wipe_normal_limit`, `wipe_admittance` | 접촉 유지·회복을 위한 법선 보정. 기본 누적 범위 ±0.006 m, 40 N 즉시 실패와 단계/전체 시간 제한 유지 |

새 소유 Franka는 원본 Drive 목표를 팔 7개 관절의 초기 JointState로 작성하고 PLAY에서 물리가 적용합니다. Drive 목표·이득·한계·손가락 설정은 바꾸지 않습니다. 원본의 양의 질량과 무게중심을 유지하면서 11개 본체의 관성을 collider 형상에서 계산하도록 준비합니다. STOP에서 작성한 `physics:diagonalInertia=(0,0,0)`은 자동 계산 요청이며 PLAY 초기화 후 실제 관성이 결정됩니다. 이는 형상 기반 근사입니다. 본체·collider·단위·질량 조건이 맞지 않으면 거절하며, Bind 대상과 공유 NVIDIA 원본에는 이 초기화를 적용하지 않습니다.

새 소유 PhysicsScene은 TGS와 Scene 반복 하한 1/0을 사용합니다. Jetbot의 개별 위치/속도 반복 32/1, 시간 간격과 다른 강체 설정을 덮어쓰지 않습니다. `enableExternalForcesEveryIteration`은 작성하지 않으며 확인한 SDK 기본값은 false입니다. 이미 있는 PhysicsScene은 그대로 재사용하므로 해당 Stage의 접촉·정착 동작은 실제 실행으로 확인해야 합니다.

새 레버·밸브·해치의 수동 힌지 감쇠는 0.05 N·m·s/rad이며 USD 각도 단위에 맞춰 약 0.000872665 N·m·s/deg로 기록합니다. 직선 장치는 0.4 N·s/m를 사용합니다. 버튼·스프링·서랍은 prismatic joint와 회전 잠금 `lockedRotAxis=7`을 사용하며 Bind 장치의 감쇠는 수정하지 않습니다. 버튼·스프링 시험 플래튼과 서랍 carriage는 중력이 보상된 장치를 가정하고 해당 강체의 중력을 비활성화합니다. 핀·해치의 중력은 유지합니다.

팔은 관절 목표로, Jetbot은 바퀴 목표로 제어합니다. 성공을 만들기 위해 fixture의 포즈나 속도를 덮어쓰지 않습니다. 같은 팔 목표는 계산한 IK 해를 유지하며, 목표·베이스가 바뀌면 다시 풉니다. IK 위치 허용오차는 0.0001 m(닦기 0.00001 m), 자세는 0.01 rad이며 실제 작업 성공 조건과 구분합니다. 이전 해에서 한 번만 풀고 어느 관절이든 0.10 rad보다 큰 목표 변화가 생기면 구동 전에 실패합니다. 특이점 근처에서는 경로가 거절될 수 있습니다.

핀은 투영 입구 여유 3 mm가 0.2초 유지된 뒤 하강하고 2 mm 아래에서 정렬을 다시 확인합니다. 속도 범위 안에서 XY 보정과 하강을 분배하고 1 mm 림 보호·후퇴 및 40 N 제한을 유지합니다. 레버·밸브는 놓은 뒤 이격점으로 물러나며, 핀·레버·밸브의 완료에는 해제 후 자세 정착이 필요합니다. 해치는 중력 하에서 **그리퍼로 잡은 유지**를 측정하며, 놓아도 열린 상태가 유지된다는 뜻은 아닙니다.

닦기는 법선 보정 범위 진입 후 기본 2 mm/s로 접근하고 실제 접촉 위치·허용 힘이 150 ms 유지되면 시작합니다. 힘 범위를 벗어나면 법선 방향으로 접촉을 회복한 뒤 수평 진행을 재개합니다. 측정은 전체 접촉 하중 크기이며 법선 힘만 분리한 값은 아닙니다. 접촉 coverage를 측정하며 오염 제거 성능을 판단하지 않습니다.

정착 측정 `resolved_fixture_motion_v1`은 물리 단계 후 native PhysX와 tensor의 자세를 대조하고 두 경로의 연속 위치·각도 변화율을 검사합니다. 누락·반복 단계나 시간 불연속을 유지 시간에 포함하지 않으며, Stage·body·handle 변경이나 두 경로 불일치는 거절합니다. UI 조회는 측정 이력을 진행시키지 않습니다. 원래 solver 속도는 `fixture_speeds` 진단값으로 보존하고 이동 로봇의 차체·yaw 속도 검사는 별도로 유지합니다.

견인은 실제 구면 히치를 쓰되 `excludeFromArticulation=true`로 카트를 로봇 articulation에서 분리합니다. 차체 루트와 같은 시점의 차체·카트 포즈로 히치 오차를 검사하며 Bind 메타데이터·루트·단위가 맞지 않으면 구동 전에 거절합니다. 폭 검사는 PhysX collider 레이와 자세에 기반한 시뮬레이션 검사이고, 스프링 강성은 접촉 하중·변위 추정치입니다.

## 환경·의존성과 원본 자산

기본 12종을 실제 검증한 환경은 **Isaac Sim Full 6.0.0-rc.59**, Kit **110.1.1+production.305458.6312fa25.gl**, PhysX **110.1.11**, `omni.ui` **3.1.3**, Lula **4.1.2**, motion generation **8.2.8**입니다. Windows 11 Pro 25H2, RTX 4070/driver 591.86에서 확인했습니다. 다른 SDK·Linux·TwinX profile·하드웨어 지원은 이 결과만으로 선언하지 않습니다.

`config/extension.toml`은 Kit UI/USD/timeline/PhysX/async/commands/viewport와 Isaac core prims/utils, manipulator examples, motion generation, wheeled robots를 의존성으로 선언합니다. `validation_api`나 MCP는 Extension 내부 동작에 필요하지 않습니다. 로봇·Grid 자산은 ZIP에 포함하지 않고 다음 NVIDIA 원본을 참조하므로 해당 자산에 접근할 수 있어야 합니다.

- [Franka Panda USD](https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.0/Isaac/Robots/FrankaRobotics/FrankaPanda/franka.usd)
- [Jetbot USD](https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.0/Isaac/Robots/NVIDIA/Jetbot/jetbot.usd)
- [Grid 환경 USD](https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.0/Isaac/Environments/Grid/default_environment.usd)

버튼·서랍·해치·패널·장애물 등은 직접 계측하기 위한 primitive 실험 fixture입니다. 로봇을 primitive로 대체하지 않습니다. 실제 측정과 전후 화면의 검증 근거는 [VALIDATION.md](VALIDATION.md)를 확인하세요.

## Robot Inspector와 자동화

optional `isaacsim.robot.schema.ui`가 로드된 경우, 확인한 **0.3.4·0.3.5·0.4.1 SDK와 메서드 AST**에만 Inspector 호환 보완을 적용합니다. 0.3.x는 다섯 메서드, 0.4.1은 분리된 비동기 생성·표시 상태 처리까지 일곱 메서드를 확인하며, 준비 이후에도 SDK 버전·소유자·adapter 계약을 다시 검사합니다. 기존 읽기 작업의 종료를 기다리고 갱신을 Kit main thread에서 처리하며 연속 요청은 다음 프레임에 모읍니다. 0.4.1에서는 갱신 중 새 요청을 보존하고 이전 취소 작업이 재개된 창의 새 작업을 지우지 않게 합니다. Inspector를 자동 활성화하거나 설치 SDK 파일을 수정하지 않습니다. 미로드 상태는 추가 의존성 없이 사용할 수 있고, 알 수 없는 SDK·추적 불가능한 읽기 작업은 Stage 변경 전에 거절합니다.

확인된 읽기 전용 executor는 완료 후 종료하며 보완은 Extension을 비활성화·reload해도 Isaac 프로세스 종료까지 유지합니다. `compat.status()`로 준비 상태·SDK 지문·갱신 횟수·스레드를 확인할 수 있습니다. 다른 SDK나 큰 Stage에서의 응답성은 별도 확인 대상입니다.

MCP로 UI 설정을 입력하는 경우 최신 도구의 `action="type", text=json.dumps(config)`를 사용하고 `value`를 생략합니다. `text`가 노출된 새 MCP host인지 먼저 확인하세요. 선택은 기존 `value=<index>`, 빈 문자열 입력은 `value=""`를 사용합니다. 이 외부 자동화 경로는 Extension 설치 의존성이 아닙니다.
