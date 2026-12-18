# 가자! 겐씨 ～석양의 목수 이야기～ — PSP

PSP **가자! 겐씨 ～석양의 목수 이야기～ (`いくぜっ！源さん ～夕焼け大工物語～`, `ULJS00141` v1.01)** 한국어 패치 및 번역 소스 저장소입니다.

> **현재 상태: v1.0 정식 배포 (텍스트 100% · UI/배경 그래픽 99곳 · 동영상 자막 3편 · 전용 커스텀 한글 폰트 적용)**

<!-- game-preview:start -->
<p align="center">
  <img src="img/title.jpg" alt="가자! 겐씨 ～석양의 목수 이야기～ — 타이틀 화면" width="600">
</p>

**타이틀 화면** — PPSSPP 에뮬레이터에서 패치된 `v1.0` ISO로 직접 부팅하여 캡처한 화면입니다.
<!-- game-preview:end -->

---

## 다운로드 및 패치 적용 방법

1. **[Releases 페이지](https://github.com/akuma815/psp-ikuze-gensan-kr-patch/releases/latest)**에서 `Ikuze_Gensan_KR_v1.0_20261218.zip`을 다운로드해 압축을 풉니다.
2. `가자! 겐씨 한글패치 v1.0.exe`를 실행합니다. *(반드시 `data` 폴더와 같은 위치에서 실행)*
3. 보유 중인 원본 PSP ISO 파일을 프로그램 창에 **드래그 앤 드롭**(또는 `[ISO 파일 선택...]` 버튼 클릭)합니다.
4. 자동으로 원본 ISO 여부(크기 및 SHA-256)를 검증하며, **`✔ 원본 ISO 확인 완료!`** 문구가 뜨면 **`한글 패치 적용`** 버튼을 누릅니다.
5. 약 10~20초 뒤 원본 ISO와 같은 폴더에 `[원본파일명] [한글패치 v1.0].iso`가 생성됩니다. (원본 ISO는 수정되지 않습니다.)

---

## 프로젝트 개요 (v1.0 한글화 범위)

1. **게임 내 전체 텍스트 100% 한글화 (`2,217`건 전수 번역 및 자연화 검수)**
   - `BOOT.BIN` (1,800건) 및 전 스테이지 14개 오버레이(`MAP/*.BIN`, 417건) 포인터 기반 무손실 추출·재삽입
   - 캐릭터별 말투(겐씨 쾌활한 반말, 칸나 양, 쿠로모쿠 효스케 동남방언 사투리풍 등) 및 용어 통일
   - 인게임 제어 코드(`$j` 직업명 치환, `$b0~$b5` 버튼 아이콘, `$c0/$cf` 색상 코드 등) 100% 보존 및 대사창 줄바꿈 최적화
2. **전용 커스텀 한글 폰트 제작 (`RiaSans-Bold` 기반 PSP `PGF0`)**
   - `RiaSans-Bold.ttf` (SIL Open Font License)로 KS X 1001 2,350자 + 전각 기호 + 반각 ASCII(`2,604`자)를 PSP 표준 4bpp RLE `PGF0` 포맷으로 직접 빌드
   - 원본 `DFKANTEIRYUW6.PGF`와 동일한 세로 기준선 및 반각 숫자 자간을 맞춰 `No.001` 겹침 및 식재료 획득창 잘림 방지
3. **UI · 메뉴 · 직업 카드 · 아이템 · 말풍선 그래픽 한글화 (`CMN.DAT` 72종)**
   - 타이틀 로고, 메인/일시정지/옵션/조작 설정/도시락/게임오버(`SSD/GAMEOVER.SSD` 4글자 대칭 레이아웃 패치)
   - 목판 직업 카드 9종(원본 나뭇결 복원 음각 스타일) + 미카 3D/2D 부채(`축`), 파워업(`힘/방/기`), 완료 도장(`완료`), 허무승 불경 6종, 인게임 NPC 말풍선
4. **전 스테이지 3D 배경 간판 · 소품 텍스처 한글화 (`MAP/*.DAT` 27곳)**
   - 겐씨 집 미닫이문(`겐`), 시로의 집, 베란메탕(`여/남/베란메탕`), 중화소바·라멘 노렌/홍등, 바다의 집, 방송국, 폐병원, 야구장, 다이쿠맨 히어로 쇼, 쿠로모쿠파 본사 등
5. **게임 내 동영상 한글 자막 3편 수록 (`PSMF/*.pmf`)**
   - 오프닝(`V4_OP.pmf`), 엔딩곡 이이다 마이 「Color」 가사(`V4_END.pmf`), 특전 웹 애니메이션 「D-1 그랑프리」 전편(`V4_ANIM.pmf`)
   - 소니 UMD Stream Composer 규격(`0xBF` AU 크기 테이블 + 59프레임 연속 GOP 패킹) 준수, 원본 LBA in-place 교체
6. **XMB / 세이브 데이터 메타데이터 한글화**
   - `PARAM.SFO` 게임 타이틀 한글화 (`가자! 겐씨 ~석양의 목수 이야기~`)
   - `ICON0.PNG` / `PIC0.PNG` (PSP_GAME 및 CMN.DAT 세이브 데이터 아이콘 동시 교체)

---

## 지원 원본 및 타깃 해시

| 항목 | 디스크 ID / 파일명 | 크기 (bytes) | SHA-256 |
|---|---|---:|---|
| **지원 원본 (ISO)** | `ULJS00141` v1.01 | 237,273,088 | `7997291EC677FFC1B2E77871B0533373989C7E7CBD20FF8CA2BDD0681E81E6C7` |
| **패치 결과 (v1.0 ISO)** | `ikuze_gensan_kr_v1.0.iso` | 309,899,264 | `8A8799F04BC8B306E2AC4BC3CFB77A63DCFFEB39118EE534D2D0711661653E23` |
| **차분 패치 (xdelta3)** | `ikuze_gensan_kr_v1.0.xdelta` | 91,418,671 | `B12A8B58AF3425E2C9C69C8C8969A27BA2E46389008A075109C73F729F78A0B9` |

> [!IMPORTANT]
> 본 저장소는 저작권 보호를 위해 원본 ISO 또는 수정된 ISO 바이너리를 일절 제공하지 않습니다.

---

## 소스 재빌드 안내 (Build from source)

Python 3.11+ 환경에서 원본 ISO를 `original/` 폴더에 배치한 뒤 다음 명령어로 `v1.0` ISO를 100% 동일하게 재현할 수 있습니다:

```powershell
# 1. 파이프라인 단위 테스트
py -B workspace/tests/test_pipeline.py

# 2. 정식 릴리스 ISO 빌드
py -B workspace/scripts/build_product.py --policy release_candidate --out build/ikuze_gensan_kr_v1.0.iso
```

---

## 크레딧과 문의

- **한글 패치 및 역공학**: [AKUMA815](https://github.com/akuma815)
- **원작 저작권**: © 2008 IREM SOFTWARE ENGINEERING INC. / © SANYOBUSSAN CO., LTD. / © T2i Entertainment CO., LTD.
- **오픈소스 및 폰트**: RiaSans-Bold (SIL OFL), 한컴 말랑말랑 Bold (비트맵 UI 렌더링), xdelta3 (Apache 2.0)
- **[버그 신고 및 문의](https://github.com/akuma815/psp-ikuze-gensan-kr-patch/issues)**
- **[한글 패치 아카이브](https://akuma815.github.io/)**
