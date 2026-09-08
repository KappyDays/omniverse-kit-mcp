# Twin Foundations Lab

USD Composer에서 **Digital Twin → Omniverse → OpenUSD**의 관계를 직접 확인하는
약 15–20분 분량의 입문용 Kit Extension입니다.

작은 냉각 설비 하나를 관찰하고, 두 번째 설비를 참조로 배치하고, 설계안을 바꾸고,
모의 센서를 연결한 뒤, 운영 데이터와 가정을 서로 다른 USD Layer로 분리합니다.
설명만 표시하는 튜토리얼이 아니라 실제 USD 장면을 수정하고 합성 결과를 읽습니다.

## 시작하기

1. USD Composer에서 현재 작업을 저장합니다.
2. **Window → Extensions**를 엽니다. Extension 검색 경로에 이 폴더의 **부모 폴더**를
   추가합니다. 저장소 배치에서는 `kkr-extensions`이며, ZIP 배포에서는 압축을 푼 상위 폴더입니다.
   기존 경로 설정을 삭제하거나 교체하지 마세요.
3. `Twin Foundations Lab` 또는 `omni.mycompany.twin_foundations`를 검색해 활성화합니다.
4. 열린 패널에서 현재 작업을 저장했다는 체크박스를 선택한 뒤 **Open a fresh learning lab**을 누릅니다.
5. **Next >**로 실험을 진행합니다. 패널을 닫았다면 **Window → Twin Foundations Lab**으로 다시 엽니다.

활성화만으로 Stage는 바뀌지 않습니다. **Open a fresh learning lab**을 눌러야 새 실습
장면으로 전환되며, 기존 Stage의 저장되지 않은 변경은 자동으로 저장하지 않습니다.
실습 중에는 Composer Timeline을 정지해 두세요. 모의 센서 갱신은 Timeline 재생과 무관합니다.

Kit 110.1.2의 USD Composer를 대상으로 구현했습니다. 독립형 Extension으로
`validation_api`, MCP, Nucleus, Isaac Sim, 인터넷 연결 없이 동작합니다.
앱 UI는 이 저장소의 `omni.ui` 글꼴 정책에 따라 영어이며, 아래 안내는 한국어입니다.

## 체험 순서

| 단계 | 직접 해 볼 일 | 알아야 할 것 |
|---|---|---|
| 1. The big picture | **Focus Unit A**로 장면과 Stage 트리에서 설비 찾기 | OpenUSD는 장면 데이터·합성, Kit는 앱 확장 기반, Composer는 앱, RTX는 렌더링 |
| 2. A scene is a tree | **Inspect Housing prim**으로 경로와 `Cube` 타입 확인 | Stage는 합성된 장면, Prim은 경로가 있는 객체, Attribute는 타입이 있는 값 |
| 3. Reuse with References | **Add Unit B**, **Toggle shared service rail** | 두 경로가 같은 `cooling_unit.usda`를 참조하므로 노란 레일이 함께 변경됨 |
| 4. Try a design Variant | A를 **Enhanced**로 변경 | A에만 청록색 방열핀 다섯 개가 나타남. B는 Standard 유지 |
| 5. Connect observations | **Connect → Set 90 C → Disconnect**, 이후 슬라이더를 낮춤 | 연결 중에는 램프·온도계가 바뀌고, 끊으면 트윈은 마지막 값을 유지하며 sample age가 증가 |
| 6. Separate layers | **Apply 35 C → Mute → Clear** | 강한 Layer가 약한 값을 가려도 원본 의견은 남음. 하단 opinion stack으로 확인 |

각 실험에는 짧은 이해도 질문이 있습니다. **실제 조작과 정답**이 모두 충족되어야
진행 표시가 완료됩니다. 질문은 몇 번이든 다시 풀 수 있고, 순서 이동은 자유롭습니다.
3단계에서 B를 먼저 추가해야 두 설비를 비교할 수 있습니다.
중앙의 실험 설명만 스크롤되며, 하단 관찰 값과 Focus/Export 버튼은 계속 보입니다.
**Check your understanding**을 펼치면 질문이 나타납니다. **Focus lab**은 현재 화면
비율에 맞춰 두 설비와 격자가 들어오도록 카메라를 조정합니다.

### Digital Twin을 어떻게 이해하면 될까요?

3D 모델에 데이터를 붙이는 것부터 출발할 수 있지만, 그림이 실제 설비의 현재 상태와
연결되는지, 식별자가 일치하는지, 데이터가 얼마나 오래됐는지를 함께 확인해야 합니다.
이 실습은 그 연결 구조를 가르치는 **모의 센서 기반 학습 모델**입니다.
실제 설비를 연결한 운영용 디지털 트윈으로 소개하면 안 됩니다.

- 슬라이더: 외부에서 들어오는 센서 값을 흉내 냅니다.
- `twin:assetId`: 어떤 설비의 관측인지 구분하는 예제 식별자입니다.
- `twin:temperatureC`: 모의 관측이 기록되는 실제 USD Attribute입니다.
- 램프·온도계: 온도 Attribute와 함께 갱신하는 시각화입니다.
- sample age: 마지막 모의 샘플을 수신한 뒤의 시간입니다. 연결 해제를 숨기지 않습니다.
- what-if 35 C: 사용자가 작성한 가정입니다. 냉각 해석이나 예측 결과가 아닙니다.

온도 경계 `60 C`, `75 C`, Standard/Enhanced의 capacity label은 교육용 임의 값입니다.
물리 해석, 안전 진단, 장비 제어, 실제 IoT 연결, 협업 동기화는 구현하지 않습니다.
Reference를 쓴다고 자동으로 USD instancing이 되는 것도 아닙니다. 본 실습은
`instanceable`을 켜지 않아 참조와 인스턴싱 개념을 혼동하지 않도록 했습니다.

## 실제 파일과 장면 구조

```text
lab.usda                         합성 진입점
  what_if.usda                   강함: 가정한 35 C, 램프와 온도계 의견
  telemetry.usda                 모의 센서의 온도, 램프와 온도계 의견
  layout.usda                    설비 배치, A의 Variant 선택, 조명·카메라·격자
    /World/Lab/Unit_A ─┐
    /World/Lab/Unit_B ─┴─ Reference → cooling_unit.usda
                                      원본 형상, 기본값 22 C, VariantSet
```

위 강도 순서는 **이 실습의 레이어 구성**입니다. OpenUSD 전체의 모든 composition arc에
적용되는 일반 우선순위표는 아닙니다. Variant 내부 의견과 참조의 합성 규칙도 별도로 존재합니다.

장면의 모든 형상은 직접 만든 단순 교육용 fixture입니다. 실제 제품 CAD나 NVIDIA 공장
자산을 흉내 내는 대체물이 아닙니다. 격자 간격은 1 m이고 Stage는 Z-up, metres 단위입니다.

## 내보내기와 보존

패널 하단 **Take the lab with you / export**를 펼쳐 저장할 부모 폴더를 지정하고
**Export layered USD package**를 누릅니다.

- 항상 새로운 `twin-lab-<unique-id>` 폴더를 만듭니다. 기존 파일은 덮어쓰지 않습니다.
- `lab.usda`를 열면 됩니다. 별도 Extension 없이 정적인 장면과 USD 구조를 볼 수 있습니다.
- 형상·Layer·Reference·Variant를 유지하며 flatten하지 않습니다.
- `session.usda`에는 `/World/Lab`의 세션 의견과 실습 카메라의 변환·렌즈 설정을 보존합니다.
  Composer 내부 카메라, Gizmo, `/Render` 정보는 제외합니다. 일반 프로젝트 전체를 백업하는
  Export가 아니므로 실습 밖에서 추가한 객체를 보관하려면 Composer의 저장 기능을 사용하세요.
- 패키지 밖의 USD·텍스처 의존성이 발견되면 성공으로 처리하지 않습니다. 추가한 외부 자산을
  제거하고 다시 시도하세요. 실패 메시지에 표시되는 폴더는 완성된 배포본이 아닙니다.
- mute된 Layer 파일도 복사하지만, 그 Layer는 내보낸 root의 subLayers 목록에서 제외합니다.
  따라서 다시 열 때 현재 보이는 값이 재현됩니다. 제외된 파일을 나중에 다시 subLayer로 넣을 수 있습니다.
- `learning-record.json`에 수행한 조작과 모의 데이터라는 사실을 기록합니다.
- **내보내기는 모의 센서 연결, 타이머, UI 진행 상태를 재개하는 기능이 아닙니다.**
  다시 체험하려면 Extension에서 새 실습을 시작하세요.

실습을 열 때는 OS 임시 폴더에 독립된 USD 파일을 생성합니다. 실습 중 변경은 메모리에
존재하므로 보관하려면 **Export**를 사용하세요. Extension을 끄거나 패널을 닫아도
현재 Stage와 내보낸 파일을 삭제하지 않습니다. 다른 Stage를 열면 샘플링을 중단하고
새 Stage에는 쓰지 않습니다. Undo 대신 각 실험의 반대 조작, **Clear what-if**, 새 실습을
사용합니다. 이 Extension의 직접 USD 편집은 Composer Undo 스택에 등록되지 않습니다.

## 개발 및 검증

저장소 루트에서 기존 개발 환경을 이용합니다. `pip install`은 필요하지 않습니다.

```powershell
uv run --no-sync pytest kkr-extensions/omni.mycompany.twin_foundations/workshop/tests -q
uv run --no-sync ruff check kkr-extensions/omni.mycompany.twin_foundations
uv run --no-sync ruff format --check kkr-extensions/omni.mycompany.twin_foundations
```

테스트는 실제 `pxr.Usd`로 파일을 만들고 합성·재열기를 검증합니다. UI를 mock으로
성공 처리하지 않습니다. 실제 앱 검증 절차와 결과는 [QA_CHECKLIST.md](QA_CHECKLIST.md)를 봅니다.
Extension Python 변경 후에는 `extension_reload`로 명시적으로 반영하고,
dependency 변경 시에만 저장소의 앱 재시작 절차를 따릅니다.

## 참고한 공식 문서

- [NVIDIA Omniverse platform overview](https://docs.omniverse.nvidia.com/dev-overview/latest/platform-overview.html)
- [Kit 110 extension configuration](https://docs.omniverse.nvidia.com/kit/docs/kit-manual/110.0.0/guide/extensions_advanced.html)
- [OpenUSD introduction](https://openusd.org/release/intro.html)
- [OpenUSD: sublayers and references](https://openusd.org/release/usdfaq.html)
- [OpenUSD VariantSet API](https://openusd.org/release/api/class_usd_variant_set.html)

SDK 코드 확인 기준: 설치된 Kit 110.1.2, `omni.ui` 3.2.0 stub.
정적 USD 테스트는 Python 3.12.13 / OpenUSD 26.05에서 20개 통과했고,
격리된 OpenUSD 25.11 환경에서도 같은 20개가 통과했습니다. 앱 내부 검증과 구분합니다.
