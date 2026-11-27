# Asset Layout Workbench

기존 USD 에셋 하나를 측정해 행·열로 배치하고, 재사용할 수 있는 USD 레이어로
저장하는 독립 Kit Extension입니다. MCP나 validation_api 없이 Kit SDK를 직접
호출합니다. 현재 버전은 **정적 배치 작성**을 지원하며 로봇 제어·물리 검증을
제공하지 않습니다. 실제 앱 검증 상태는 [QA](QA_CHECKLIST.md)를 확인하세요.

원하는 배치 설정과 별도 창 이름을 가진 독립 extension을 만들려면
[워크플로 생성 절차](../../docs/references/workflow-extension-creation.md)를
사용하세요. 생성물은 이 Workbench를 import하지 않으며 각자 소유 레이어를
복구·정리합니다. 설정·UI·Kit 동작 코드는 생성한 폴더에서 수정할 수 있습니다.
템플릿 0.2.0의 `--template assembly`는 서로 다른 에셋을 이름 있는 그룹으로
묶어 한 번에 배치·복구·정리하고, 상대 경로로 연결된 USD 묶음으로 저장합니다.
원래 Workbench 패널은 단일 에셋용이며, 조립 패널은 생성한 extension에 있습니다.

버전 0.6.0부터 단일 배치 패널에서도 **Save recipe JSON**으로 현재 입력값을
저장하고 **Load recipe**로 다시 불러올 수 있습니다. 절대 출력 폴더를 지정하면
매번 새 JSON 파일을 만들며, 기존 파일을 덮어쓰지 않습니다. JSON은 현재 입력값을
저장하므로 편집 중인 필드와 이미 만든 배치가 다르면 두 결과도 다릅니다.
실제 배치의 USD를 저장하려면 **Save layout USD**를 사용하세요.

불러오기는 입력 필드만 바꾸며 Stage나 에셋을 로드하지 않습니다. 진행 중인 빌드나
기존 배치가 있으면 취소·Cleanup 후 불러오세요. 잘못된 파일은 기존 입력을
유지합니다. 저장한 JSON을 생성기의 `--config`에 전달하면 같은 기본값을 가진
독립 extension을 만들 수 있습니다. 에셋은 외부 참조로 유지됩니다.
조립 기능의 실제 앱 검증 상태는 QA에서 별도로 구분합니다.
템플릿 0.3.0에서는 조립 패널 안에서 그룹을 추가·수정·삭제하고 레시피 JSON을
새 파일로 저장할 수 있습니다. 입력 후 `Apply group`으로 적용하거나 `Add group`으로
추가하세요. 적용하지 않은 변경은 빌드·그룹 전환·레시피 저장을 막으며, `Reset fields`로
되돌릴 수 있습니다. 완성한 조립이 있으면 Cleanup 후 설정을 바꿉니다.

## 사용 순서

0.5.0부터 이미 Stage에 있는 에셋이나 그 하위 prim을 하나 선택하고
`Use selected asset source`로 원본 URL을 입력 초안에 가져올 수 있습니다.
직접 작성한 로컬 USD라면 먼저 `Use an authored USD file`을 체크하세요.
위치·회전·크기는 복사하지 않으며 선택만으로 Stage를 바꾸거나 에셋을 로드하지
않습니다. 조립 패널에서는 이어서 `Apply group`을 눌러야 레시피에 반영됩니다.
여러 참조, sub-prim 대상, variant·재질·하위 내용 수정처럼 원본만 가져오면
내용이 빠질 수 있는 경우에는 거절합니다. 수정된 조립은 별도의 authored USD로
저장해 재사용하세요. 다운로드 캐시를 authored 파일로 간주하지 않습니다.

1. Kit의 Extension search path에 이 폴더의 상위 `kkr-extensions`를 추가하고
   `omni.mycompany.asset_layout`을 활성화합니다. 활성화는 Stage를 만들거나
   교체하지 않습니다. 패널은 `Window > Asset Layout Workbench`로 다시 엽니다.
2. 편집 가능한 **Z-up Stage**를 열고 타임라인을 **STOP**으로 둡니다.
   [에셋 검색](../../docs/invariants/asset-discovery.md)에서 찾은 전체 HTTPS USD
   URL을 입력합니다. 템플릿 0.4.0부터 직접 작성한 USD는 `Use an authored USD file`을
   선택하고 절대 파일 경로를 입력해 재사용할 수 있습니다. 다운로드한 에셋 캐시를
   대신 입력하는 용도가 아닙니다. 파일 URI·공유 경로·링크/정션은 거부합니다.
3. Rows, Columns(합계 최대 100개), Gap X/Y, Yaw, Origin X/Y,
   Ground height를 지정합니다. 거리 입력은 Stage 단위와 관계없이 **미터**입니다.
   Origin은 첫 번째 에셋의 바운딩 박스 XY 중심이며 Ground height는 측정한
   박스 바닥입니다. Gap은 회전 후 월드 축 기준 박스 사이의 여유입니다.
4. `Build layout`을 누릅니다. 대표 에셋 한 개를 먼저 로드하고 단위·Y/Z 축을
   변환한 뒤 크기와 바닥 위치를 측정해 복제합니다. 생성한 익명 sublayer만
   수정하며 현재 편집 대상은 유지합니다. `Cancel build`는 진행 중인 배치를
   취소하고 부분 레이어를 정리합니다. 로드 제한은 Kit update가 진행되는 동안
   180초입니다. 메인 루프가 멈춘 앱을 강제로 복구하는 기능은 아닙니다.
5. `Frame layout`을 눌러 실물 크기·방향·재질·여유 공간을 확인합니다.
   필요하면 `Cleanup layout` 후 값을 바꿔 다시 생성합니다. Cleanup은 생성한
   레이어를 Stage에서 분리하며 다른 레이어와 Stage 내용은 보존합니다.
6. 절대 출력 폴더를 입력하고 `Save layout USD`를 누릅니다. 고유 이름의
   `.usda` 파일을 새로 만들며 기존 파일을 덮어쓰지 않습니다. **이 배치만**
   저장하며 주변 Stage, 카메라, 외부 에셋 원본은 포함하지 않습니다.
7. 저장 파일을 다른 Stage에 payload/reference로 넣거나 별도 Stage로 열어
   재사용합니다. 원본 에셋과 재질은 외부 링크이므로 다시 열 때 접근 가능한
   네트워크/에셋 서버가 필요합니다. 오프라인 패키지가 아닙니다.
   직접 작성한 USD를 입력한 경우에는 그 절대 경로와 원본의 상대 경로 의존 파일도
   유지해야 합니다. 원본 파일은 수정하거나 저장 묶음에 자동 복사하지 않습니다.

## 보존과 한계

- 직접 작성한 USD의 파일 접근 여부는 Build 전에 확인합니다. 이미 로드된 원본에
  미저장 변경이나 디스크와의 차이가 있으면 명시적 저장/리로드를 요청하며 다른
  Stage도 사용하는 레이어를 강제 리로드하지 않습니다. 비교 대상은 원본 루트이며
  모든 하위 의존 파일의 최신성을 보증하지 않습니다. 원본이 사라져도 기존 소유
  배치의 Recover/Cleanup은 가능합니다. 실제 앱 검증 상태는 QA를 확인하세요.

- 완료한 배치는 Extension 비활성화/리로드 후에도 남습니다. 같은 Stage에서
  `Recover controls`를 누르면 생성한 익명 레이어의 설정·제어를 복구합니다.
  다시 연 저장 파일은 사용자 데이터이며 자동 Cleanup 대상으로 인수하지 않습니다.
  익명 레이어를 보존하려면 앱을 닫기 전에 반드시 위 저장 절차를 수행하세요.
- 생성한 레이어 내부에 사용자가 추가한 내용도 Cleanup 때 함께 분리됩니다.
  별도 루트 prim 또는 sublayer가 추가되면 자동 정리를 거부하고 수동 보존을
  요청합니다. 실패·취소 중 정리가 거부되어도 레이어를 남기고 이유를 표시합니다.
- Stage 교체·타임라인 시작·Stage 단위 변경을 감지하면 진행 중인 생성을
  중단합니다. 단위 변경 후에는 Cleanup하고 다시 생성하세요. 편집 중인 기존
  배치가 있으면 덮어쓰지 않고 먼저 Cleanup을 요구합니다.
- 에셋은 default prim과 유한한 visible geometry, 상속 가능한 transform이
  필요합니다. `resetXformStack` 에셋은 배치 변환을 무시할 수 있어 거부합니다.
  원본 단위/축이 없으면 OpenUSD 기본값(센티미터/Y-up)을 사용하고 결과에
  authored 여부를 기록합니다. 잘못된 원본 메타데이터를 추론해 고치지 않습니다.
- Kit의 자동 축 회전 설정과 무관하게 생성 레이어의 로컬 변환만 제거하고
  원본 변환을 보존하여 변환을 한 번 적용합니다. 정적 에셋은 instanceable로
  작성합니다. Articulation/캐릭터의 개별 자식 제어용으로 사용하지 마세요.
- 바운딩 박스 간격은 충돌·접촉·로봇 도달성 검증이 아닙니다. 타임라인을
  재생한 결과는 이 기능의 검증 범위 밖입니다. 완성 배치 전체의 Undo 대신
  `Cleanup layout`을 사용합니다.
- MCP로 검증할 때는 [USD load guard](../../docs/invariants/usd-load.md)에 따라
  로그 캡처 훅을 닫고 성공 여부를 확인한 후 UI Build를 누릅니다. 이 Extension은
  로그 캡처 훅을 생성하지 않으며 다른 Extension의 훅을 제어하지 않습니다.

## 개발 진입점

- `layout.py`: 설정 검증, USD 단위/축 변환, 측정 배치, 레이어 소유권, 저장.
- `runtime.py`: Kit main loop payload 로드, 준비 상태, 취소/실패 시 정리.
- `extension.py`: 사용자가 직접 편집하는 UI와 버튼. UI 문자열은 영어입니다.
- `get_runtime()`: 현재 인스턴스의 상태와 `session.report`, `last_export`를
  조회하는 개발용 진입점입니다. UI 버튼 검증을 직접 메서드 호출로 대체하지 않습니다.

원본 에셋은 변경하지 않습니다. 로드 방식은 NVIDIA의
[CreatePayloadCommand](https://docs.omniverse.nvidia.com/dev-guide/latest/programmer_ref/usd/references-payloads/create-payload_py_kit_cmds.html),
단위·축 해석은 [OpenUSD UsdGeom](https://openusd.org/release/user_guides/schemas/usdGeom/overview.html)을 따릅니다.
