# Isaac Sim 6.2.0 기본 전환 계획

2026-11-25 · Windows standalone / Kit 110.4.0 · 대상은 `main`의 현재 작업 사본(기준 커밋 `34bfddea`, 미커밋 변경 포함)이다. 아래 체크박스는 **앞으로 실행할 작업**이다.

**권장 순서**는 ① 설치 선택과 기존 실패를 먼저 확정하고 ② 카탈로그와 에셋 경로를 모델별로 바로잡은 뒤 ③ 새 에셋으로 로봇·센서·ROS 동작을 확인하고 ④ 기본 설정과 지원 문구를 전환하는 것이다. 공식 6.2.0 배포본은 이미 설치돼 있다. 기존 6.2 실측은 재사용할 수 있지만 저장소의 기본 실행 설정, 공식 카탈로그 표기, 시나리오 기본 에셋은 여전히 6.0이다.

## 2026-12-02 실행 결과

Windows의 네 MCP 워크스페이스가 사용하는 앱 경로를 Isaac Sim 6.2.0 / Kit 110.4.0 및 USD Composer / Kit 110.4.1로 전환했다. 이전 설치는 보존했다. 11월 계획의 체크박스와 표는 당시의 기준선이다. 진행 상태와 후속 검증은 [현재 작업 목록](../improve_0626.md#active-runtime-upgrade-and-improvement-queue--2026-12-02)에서 갱신한다.

- 6.2 Grid와 NovaCarter로 RTX 36단계, LiDAR 512점과 정리 9단계를 검증했다. ROS 2 브리지 시작 실패를 Windows DLL 검색 순서에서 재현해 수정했고, 별도 구독자가 1280×720 RGB 이미지 2,764,800바이트를 수신했다.
- Composer의 실제 앱 패키지 버전은 7.7.7이다. 릴리스 빌드에서 팔레트를 참조한 USD를 저장하고 다시 열어 메시 1개, 정점 42,725개 및 같은 경계를 확인했다.
- 6.2의 `Robots/`에도 Panda와 Jetbot의 물리용 USD가 존재한다. 현재 프로필은 이 변형을 사용한다. 별도 `Robots_Multiphysics/` 경로는 대체 변형이다. HTTP 검사와 관절·주행 검증은 구분한다. [실측 기록과 이미지](artifacts/kit-upgrade-2026-12-02/acceptance.json)

- 기본 GUI 경험 파일 `isaacsim.exp.full.kit`로도 기동했다. 네이티브 로그 기준 준비 시간은 22.60초였고, Jetbot 캡처와 센서 부착 후 정상 종료했다. 네 워크스페이스의 기본 MCP 설정에서 선택 버전도 따로 확인했다.
- Jetbot은 0.3323 m 전진하고 제동했다. 일반 MCP 호출에서 접촉력과 IMU 가속도의 연속 측정 및 시간 증가를 확인했다. FR3는 물체를 0.2623 m 들어 0.3991 m 옮겼다. 초기에 발견한 그리퍼 힘 복원 문제와 이후 검증 결과는 현재 작업 목록에 기록한다.
- 통합 시나리오 E는 카메라 3개와 정리를 포함한 33단계, F는 물리·재질 37단계, H는 10프레임의 RGB·거리·분할·라벨 출력을 검증했다. G에서는 군중 3명과 센서 2개를 확인했고, 선택 동작 `SitReading`은 실패했다. [시나리오별 실측과 남은 항목](artifacts/kit-upgrade-2026-12-02/integration.json)

## 2026-11-25 조사 당시 상태

| 항목 | 확인한 결과 | 전환 판단 |
|---|---|---|
| 설치와 실제 선택 | 로컬에서 6.0·6.2 양쪽 `VERSION`을 읽었다. 현재 프로젝트 설정으로 해석한 `effective_kit_exe`와 `effective_kit_file`은 모두 6.0.0-rc.59를 선택한다. 별도 설치된 6.2의 앱 파일은 `6.2.0`, 내부 빌드는 `6.2.0-rc.14+release.52805.02189a84.gl`이다. | 과거 공식 배포본 체크섬 기록과 일치한다. 재설치보다 **어느 Kit를 시작하는지**가 먼저다. [설치 및 출처 기록](../improve_0626.md) |
| 6.2 실측 선례 | NovaCarter + RTX 시나리오 34/34, LiDAR 512점, 소유한 렌더 리소스 정리 및 저장 후 재열기 통과. 별도 장면에서 RGB·depth 실데이터와 중앙 깊이 2.50005 m 확인. FR3 생성 확장의 취소·비활성화·복구도 후속 검증을 통과했다. | 기존 실행 경로의 회귀 기준으로 사용한다. 새 로봇 USD와 현재 소스의 조합, 또는 모든 로봇의 호환성까지 입증한 것은 아니다. LiDAR 결과 (로컬 `artifacts/lidar-resource-release-2026-11-06/acceptance.json`) · RGB·depth 결과 (로컬 `artifacts/sensor-annotator-acceptance-2026-11-06/acceptance.json`) · FR3 복구 결과 (로컬 `artifacts/logistics-workflow-2026-11-09/fr3-manipulation/lifecycle-followup/recovery-2026-11-12/parent-verification.json`) |
| 시나리오 전수 검사 | `scenarios/smoke` 39개와 `integration` 4개 모두 스키마 및 컴파일 통과. 같은 실행기의 `validate_scenario_actions`에서 42/43 통과. 파싱된 YAML 값에서 6.0 URL이 22개 파일, 33곳, 고유 주소 7개였다. | URL 개수에는 카탈로그 루트 1개가 포함된다. 호출자가 미리 여는 USD 안의 참조와 확장 기본값은 이 숫자 밖이다. [시나리오 실행기](../scripts/run_scenario_standalone.py) |
| 기존 실패 | `phase_f_combined.yaml`의 cleanup `viz_off`에서 따옴표 없는 `off`를 YAML이 `False`로 읽는다. `physics.visualize`의 허용 문자열 검사에서 실행 전에 실패했다. | 6.2 회귀와 구분할 기준선 결함이다. [실제 YAML](../scenarios/integration/phase_f_combined.yaml) |
| 호스트와 검증 범위 | 이 PC는 RTX 4070, VRAM 12,282 MiB, 드라이버 610.88이다. NVIDIA의 6.2 최소 표기는 16 GB이며 Windows 10은 지원 대상에서 제외됐다. 저장소 README는 Windows 10/11로 안내한다. | 여기서 대표 소형 장면을 검증할 수 있다. 대형 장면·다중 센서 용량까지 지원한다고 명시하려면 요건을 충족하는 별도 호스트에서 검증한다. [현재 README](../README.md) · [6.2 시스템 요구사항](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html) |

## 1. 실행 대상과 기준선 확정

- [ ] **6.0 복귀 경로를 보존하고 6.2를 별도로 선택한다.** Isaac 인스턴스 하나에서만 `ISAAC_SIM_KIT_EXE`와 `ISAAC_SIM_KIT_FILE`을 같은 6.2 설치의 `kit/kit.exe`, `apps/isaacsim.exp.full.kit`에 지정한다. 현재 두 Isaac workspace TOML은 앱 프로필과 인스턴스 번호만 지정한다. 프로젝트 루트의 공유 환경이나 사용자별 절대 경로를 저장소 설정에 덮어쓰지 않는다. MCP 서버는 별도 Python 3.12+ 환경에서 standalone Kit를 실행하므로 `pyproject.toml`에 Isaac Sim 패키지를 추가할 필요가 없다. [설정 해석](../src/omniverse_kit_mcp/config.py) · [프로필](../src/omniverse_kit_mcp/types/profile.py) · [패키지 구성](../pyproject.toml)
- [ ] **기존 YAML 오류를 먼저 수정한다.** `args: { mode: "off" }`로 바꾸고 43개 모두에 `load_scenario → compile_scenario → validate_scenario_actions`를 실행한다. 완료 기준은 액션 검사 43/43이다. 이번 문서 조사에서 제품 파일은 수정하지 않았다. [Phase F](../scenarios/integration/phase_f_combined.yaml)
- [ ] **실제 프로세스와 코드 버전을 확인한다.** 대상 Isaac workspace에서 `mcp_runtime_info`로 profile·instance·source freshness를 확인하고, 같은 인스턴스의 시작 로그에서 앱 6.2.0 / Kit 110.4.0 및 REST 준비 상태를 확인한다. 기존 6.0 에셋으로 대표 golden을 먼저 실행해 앞선 결과와 비교한 뒤 에셋을 교체한다. 프로세스 소유권, stdin 가드, Isaac 8111/8112와 Composer 8114/8115의 격리를 유지한다. [워크스페이스 실행 계약](invariants/live-worker-coordination.md) · [프로세스 수명주기](invariants/process-lifecycle.md) · [앱 격리](invariants/multi-app.md)

## 2. 카탈로그·에셋 경로 수정

- [ ] **카탈로그의 버전 출처부터 고친다.** `harvest_extension_metadata.py`의 다중 앱 설정과 구형 bootstrap 출력에 6.0 빌드·Kit 110.1.1이 고정돼 있다. `render_catalog_md.py`에는 6.0 제목이 있고, `sync_official_asset_catalog.py::profile_versions`는 고정 `PROFILE_VERSION_HINTS`를 돌려준다. 현재 로컬 `latest-isaac-sim.json`도 실제로 6.0.0 / 110.1.1을 표시한다. 선택한 설치에서 앱·빌드·Kit 버전을 읽거나 명시적으로 받아 교차검사한 다음 별도 출력에서 재생성한다. **완료 기준**은 Isaac 스냅샷이 6.2.0 / 110.4.0이고 Composer의 프로필·항목 및 기존 검증 이력이 보존되는 것이다. 이전 에셋의 `load_verified`를 새 URL에 복사하지 않는다. [확장 수집기](../scripts/harvest_extension_metadata.py) · [렌더러](../scripts/render_catalog_md.py) · [공식 에셋 수집기](../scripts/sync_official_asset_catalog.py) · [생성물 관리](references/AGENTS.md)
- [ ] **로봇 모델별 상대 경로를 카탈로그 한 곳에서 해석하도록 정리한다.** 현재 오프라인 파서가 `/Robots/`를 조합하고, 팔 프로필은 `Robots/{Vendor}/{Model}/{file}` 접미사로 조회한다. live `asset_list`도 `robots`를 `/Isaac/Robots` 한 곳에 매핑하며 URL 검증기도 같은 디렉터리 구조를 가정한다. 한 경로만 바꾸면 검색·팔 프로필·실제 브라우징이 서로 다른 USD를 반환하거나 프로필 조회가 `KeyError`로 끝날 수 있다. **완료 기준**은 대표 모델별 검색·resolve·list·프로필이 의도한 USD 또는 명시적으로 지원하는 변형을 가리키는 것이다. [로봇 목록](assets/isaac/assets/robots.md) · [오프라인 파서](../src/omniverse_kit_mcp/modules/asset_module.py) · [팔 프로필](../src/omniverse_kit_mcp/robot_arm_profiles.py) · [live 목록](../kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/asset_service.py) · [URL 검증기](../scripts/diff_asset_inventory.py)
- [ ] **22개 YAML과 YAML 밖 소비자를 함께 갱신한다.** 직접 참조 33곳은 NovaCarter 13, 기본 warehouse 10, 캐릭터 4, Franka Panda 3, full warehouse·Grid·콘텐츠 루트 각 1곳이다. `scripts/live_test_*.py`, Workcell 카탈로그, Conveyor 모델, NavMesh Playground의 UI·로봇·캐릭터 기본값도 확인한다. 6.0으로 묶인 인벤토리 테스트를 새 기본값에 맞추되 이전 버전용 fixture, 독립 SimReady URL, 날짜가 있는 증거는 용도에 따라 유지한다. [Workcell 기본값](../kkr-extensions/omni.mycompany.workcell_tasks/omni/mycompany/workcell_tasks/catalog.py) · [Conveyor](../kkr-extensions/omni.mycompany.conveyor_loop/omni/mycompany/conveyor_loop/model.py) · [Playground](../kkr-extensions/omni.mycompany.navmesh_playground/omni/mycompany/navmesh_playground/ui_panel.py) · [대표 live 스크립트](../scripts/live_test_robot_ext.py) · [인벤토리 테스트](../tests/unit/test_asset_inventory_integrity.py)

### 6.2 에셋 경로를 확인한 예

아래는 설치된 6.2의 `isaacsim.storage.native`가 지정하는 미국 기본 루트 `…/Assets/Isaac/6.2/Isaac/` 기준이다. 2026-11-25에 **아래 7개 파일 모두 NVIDIA S3 HEAD 200**을 확인했다. 이는 해당 파일의 존재를 확인한 결과다. USD 내부 참조·물리 변형·관절 이름·센서 부착 위치는 live 검사 대상이다.

| 소비자 | 6.2 루트 아래 상대 경로 | 검증할 차이 |
|---|---|---|
| NovaCarter | `Robots/NVIDIA/NovaCarter/nova_carter.usd` | 6.2 SDK의 `getting_started_robot.py` 및 RTX LiDAR 예제도 이 경로를 사용한다. `Robots_Multiphysics` 일괄 치환 시 놓치는 사례다. |
| Franka Panda | `Robots_Multiphysics/FrankaRobotics/FrankaPanda/franka/franka.usda` | 공식 예제의 진입 파일은 하위 디렉터리 한 단계가 추가되고 확장자도 바뀐다. Panda와 FR3의 관절·그리퍼 검증을 분리한다. |
| Jetbot | `Robots_Multiphysics/NVIDIA/Jetbot/jetbot.usda` | 6.2 모바일 제어 예제 경로다. 실제 바퀴 DOF·축 방향·회전 반경·제동을 확인한다. |
| 환경·캐릭터 4종 | `Environments/Simple_Warehouse/warehouse.usd`, `Environments/Simple_Warehouse/full_warehouse.usd`, `Environments/Grid/default_environment.usd`, `People/Characters/F_Business_02/F_Business_02.usd` | 각각 Stage 합성, NavMesh bake 또는 캐릭터 로드·동작까지 확인한다. |

FR3와 나머지 팔 프로필은 각 모델의 6.2 진입 파일과 PhysX 변형을 확인한 뒤 매핑한다. 카탈로그 후보의 검증 순서는 검색 → resolve → 실제 로드 → 필요 시 bbox·관절/메시 확인이다. [6.1 로봇 에셋 변경](https://docs.isaacsim.omniverse.nvidia.com/6.1.0/overview/release_notes.html#common-changes) · [프로젝트 에셋 검증 절차](references/official-asset-catalog.md)

## 3. 6.2 네이티브 회귀 검증

- [ ] 아래 표의 다섯 묶음을 순서대로 실행하고 각각 통과·실패·미실행을 기록한다. 새 에셋과 기존 에셋의 결과가 다르면 실제 URL·변형·prim 경로·관절 이름과 첫 실패 단계를 남긴다.

| 순서 | 대상 및 실제 진입점 | 통과 기준 |
|---|---|---|
| 1. 에셋 검색과 로드 | [catalog diagnostics](../scenarios/smoke/official_asset_catalog_diagnostics.yaml) → [official verify](../scenarios/smoke/official_asset_verify_live.yaml) → [로봇 로드](../scenarios/smoke/usd_load_robot.yaml) | 읽기 전용 검색은 Stage를 유지하고, 공식 verify는 Isaac 프로필과 새 검증 기록을 반환한다. verify YAML은 `min_status: load_verified`인 SimReady 팔레트를 먼저 검색한다. 새 스냅샷에서는 대상 팔레트를 실제 검증해 이 선행 조건을 채운다. NovaCarter·Panda 등은 새 URL로 각각 load·구조를 검증한다. |
| 2. RTX·물리 센서 | [로봇+RTX golden](../scenarios/smoke/robot_rtx_sensor_golden_workflow.yaml), [annotator](../scenarios/smoke/sensor_annotator_config.yaml), [contact](../scenarios/smoke/sensor_contact.yaml), [IMU](../scenarios/smoke/sensor_imu.yaml) | golden 완료·LiDAR 점 수 ≥1(기존 관찰값 512), 최종 이미지 2장 확인, STOP·release 뒤 소유 리소스 잔류 0. RGB/깊이는 실제 프레임과 유효 깊이값 확인. Contact/IMU는 `fallback_xform` 및 prim 존재만으로 실데이터 통과 처리하지 않는다. 카메라 가이드가 출력을 가리는 경우 기존 표시 상태를 기록하고 종료 시 복원한다. [센서 구현](../kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/sensor_service.py) |
| 3. 관절·그리퍼·실물형 물리 | [joint control](../scenarios/smoke/robot_joint_control.yaml), [IK](../scenarios/smoke/robot_ik.yaml), [gripper](../scenarios/smoke/robot_gripper.yaml), [FR3 pick/place](../scenarios/smoke/fr3_real_asset_pick_place.yaml), [Jetbot 우회](../scenarios/smoke/logistics_physics_detour.yaml), [접촉 밀기](../scenarios/smoke/logistics_place_and_push.yaml) | 먼저 실제 로봇·물체·충돌 형상을 갖춘 작업용 Stage 사본을 연다. FR3는 `fr3_hand/fr3_finger_joint1`과 원래 100 N → 시험 3 N 설정, 리프트 ≥0.03 m, 전달 중 접촉·이동·최종 속도 조건 및 observer 해제를 확인한다. Jetbot은 STOP → bake/query → PLAY → 물리 주행 후 `reached=true, stopped=true`. 씬 로드나 순간 위치 변경으로 물리 성공을 대신하지 않는다. |
| 4. ROS 2와 복합 시나리오 | [ROS 이미지 publisher](../scenarios/smoke/omnigraph_ros2_publisher.yaml), [Phase E](../scenarios/integration/phase_e_combined.yaml), [F](../scenarios/integration/phase_f_combined.yaml), [G](../scenarios/integration/phase_g_combined.yaml), [H](../scenarios/integration/phase_h_combined.yaml) | 기존 기록상 `rcutils.dll` 시작 실패는 수정됐지만 SDK가 추가한 `/humble/lib` 검사에는 실패했다. ROS YAML은 publisher 단계가 `continueOnFailure`이고 카메라 존재만 단언한다. 지원 판정에는 bridge 준비 후 **외부 구독자가 지정 토픽에서 유효한 이미지 메시지를 수신**한 증거가 필요하다. E는 센서·뷰포트, F는 물리·렌더, G는 캐릭터 선택 단계와 필수 단계를 구분, H는 실제 writer 출력을 확인한다. 기존 ROS 결과 (로컬 `artifacts/isaac-6-2-ros-path-acceptance-2026-11-06.json`) · [Windows ROS 경로 처리](../src/omniverse_kit_mcp/modules/process_module.py) |
| 5. 사용자 확장·배포물·Composer | [Workcell 호환 가드](../kkr-extensions/omni.mycompany.workcell_tasks/omni/mycompany/workcell_tasks/compat.py), [Workcell 의존성](../kkr-extensions/omni.mycompany.workcell_tasks/config/extension.toml), [생성되는 조작 코드](../scripts/templates/manipulation_runtime.py), [Asset Layout 검증](../kkr-extensions/omni.mycompany.asset_layout/QA_CHECKLIST.md) | 6.2 Schema UI 0.4.1 가드를 유지한다. 대표 Workcell의 Spawn/Bind·실행·Cleanup·표시 복원, wheel로 설치한 도구로 확장을 생성·패키징한 뒤 Kit에서 같은 동작을 확인한다. 공통 REST/viewport/asset 코드 변경 시 기존 Composer에서 에셋 배치·저장·재열기와 Isaac 전용 기능 격리를 확인한다. |

**수정 대상을 과하게 넓히지 않을 부분.** 실행 소스·템플릿·YAML에서 `get_sensor_reading()` 직접 호출, 제거된 Cortex나 정책 예제 `PolicyController`의 직접 import를 찾지 못했다. LiDAR는 `LidarSensor`와 프레임/annotator 경로를 쓰며, 조작 템플릿은 별도 클래스인 `MotionPolicyController`를 쓴다. 반면 Workcell이 의존하는 `isaacsim.core.prims`, `isaacsim.core.utils`, `isaacsim.robot.manipulators.examples`, `isaacsim.robot_motion.motion_generation`은 설치된 6.2의 `extsDeprecated`에 실제 존재한다. 이번 전환에서는 기존 PhysX 동작을 검증하고, 해당 API 교체 및 Newton·SysID·Isaac Lab 지원은 별도 기능 작업으로 다룬다. [조작 서비스](../kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/robot_service.py) · [6.2 변경 및 제거 목록](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/overview/release_notes.html#breaking-changes-and-deprecations)

## 4. 기본값 전환과 복귀

- [ ] 정적 검사에서 설치 경로·버전 메타데이터·로봇 상대 경로·시나리오 43개를 먼저 확인한다. 이후 `uv run --isolated --locked python scripts/verify_project_quality.py`로 전체 테스트·MCP 동기화·wheel을 검증한다. Windows의 pytest 임시 경로를 명시할 때는 프로젝트 규칙에 따라 동기화되지 않는 작업 전용 경로를 사용한다. [품질 검사기](../scripts/verify_project_quality.py) · [저장 규칙](invariants/project-records.md)
- [ ] 위 표의 증거가 갖춰지면 setup의 고정 설치 대상·출력 안내, `.env.example`, README의 버전 배지·지원 OS·실행 예, Isaac workspace 안내를 함께 갱신한다. 새 설치에서 launcher가 선택한 6.2 디렉터리에 복사되는지, 기존 설치는 설정을 보존하는지 확인한다. 프로필의 범용 기본 경로와 머신별 실제 설정을 구분한다. [setup](../setup/setup_omniverse_kit_mcp.ps1) · [환경 예시](../.env.example) · [수동 런처](../setup/launchers/isaac-sim_mcp.ps1) · [Isaac workspace](../workspaces/isaac/README.md)
- [ ] **전환 판정**에는 앱·내부 빌드·Kit·에셋 URL·물리 백엔드·필수 단계 결과·실제 관측값·정리 상태·남은 경고를 남긴다. ROS 수신이나 특정 로봇이 미검증이면 해당 범위를 명시한다. 실행 대상 불일치, 필수 시나리오 실패, 센서 데이터 누락, 소유 리소스 잔류 시에는 기본 전환을 보류한다.
- [ ] **복귀 시** 해당 인스턴스의 6.2 작업을 정리하고 기존 6.0 실행 파일·앱 파일 쌍과 그에 대응하는 카탈로그 포인터·시나리오 기본값을 함께 복원한다. 새 MCP 호스트에서 선택 버전과 6.0 golden을 확인한다. 사용자 원본 USD/설치 디렉터리와 기존 검증 파일을 덮어쓰지 않는다. [6.0 전환 당시 기록](isaac-sim-6.0.0-upgrade-sot.md) · [USD 로드 규칙](invariants/usd-load.md)

**이번 조사에서 실행한 검사**는 설정 해석, 설치본·SDK 예제 대조, 7개 HEAD 요청, 43개 시나리오의 오프라인 전수 검사, 인벤토리·다중 앱 설정·런처·시나리오 사전검사·Workcell 호환 가드 단위 테스트 **194개 통과**다. Kit 기동·ROS 구독·물리 시나리오·전체 품질 검사는 전환 실행 단계에 남겨뒀다.
