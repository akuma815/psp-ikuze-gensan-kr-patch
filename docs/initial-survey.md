# 초기 조사 보고서 — Ikuze! Gen-san - Yuuyake Daiku Monogatari (ULJS-00141 v1.01)

> 작성일: 2026-12-18  
> 기준 ISO: `original/Ikuze! Gen-san - Yuuyake Daiku Monogatari (Korea).iso` (`237,273,088` bytes, SHA-256 `7997291EC677FFC1B2E77871B0533373989C7E7CBD20FF8CA2BDD0681E81E6C7`)  
> 인벤토리 근거: [iso_inventory.json](../workspace/analysis/iso_inventory.json), [cmn_inventory.json](../workspace/analysis/cmn_inventory.json)

---

## 1. 아키텍처 및 확정 사실 (Architecture Record)

### 1.1 지원 입력 기준선 (확정)
- **플랫폼 / 미디어**: PSP UMD ISO9660 (`logical_block_size = 2048`, `file_count = 63`, 파일 합계 `219,664,929` bytes)
- **디스크 식별자**: `UMD_DATA.BIN = ULJS-00141|AC7D809F02708F62|0001|G             |`
- **PARAM.SFO**: `DISC_ID = ULJS00141`, `DISC_VERSION = 1.01`, `PSP_SYSTEM_VER = 3.93`, `TITLE = いくぜっ！源さん ～夕焼け大工物語～`
  - 파일명에는 `(Korea)`가 붙어 있으나 실제 디스크 ID는 일본어 리테일판 `ULJS-00141` rev `1.01`이다.

### 1.2 실행 파일 및 오버레이 구조 (확정)
- **`PSP_GAME/SYSDIR/EBOOT.BIN`**: `1,816,848` bytes (`~PSP` 암호화 PRX)
- **`PSP_GAME/SYSDIR/BOOT.BIN`**: `1,816,512` bytes (비암호화 MIPS ELF, 진입점 `0x089D688C`, `.text` `0x08900000` `1,411,676`B, `.data` `0x08A5A350` `390,192`B)
  - `EBOOT.BIN`과의 크기 차이는 `336` bytes(`~PSP` 헤더 크기)이나, 복호화 바이트 동일성은 아직 미검증(가설).
- **`PSP_GAME/USRDIR/MAP/MAP01..11/M_*.BIN`** (총 14개): 매직 `MWo3` (Metrowerks CodeWarrior PSP 재배치 오버레이, `BOOT.BIN`에 `.relM_xx_yy_zz.BIN` 참조 존재). 각 `493KB~598KB`, 비압축.

### 1.3 아카이브 구조 (`FAT ` / `.DAT`) (확정)
- **`PSP_GAME/USRDIR/CMN.FAT`** (`218,304`B) + **`CMN.DAT`** (`72,258,496`B): `5,653`개 엔트리
  - `FAT ` 포맷 확정:
    - `0x00`: `"FAT "` (4B), `0x04`: `uint32 count`, `0xF4`: `uint32 entry_table_off` (`0x100`), `0xF8`: `uint32 name_table_off` (`0x100 + count * 16`)
    - 각 엔트리 16B (`<IIII`): `(dat_offset, size_bytes, flags_0, name_offset_in_fat)`, `dat_offset`은 `0x40`(64B) 정렬.
  - 구성: `GMO` 2,712개, `GIM` 1,270개, `SSD` 1,188개, `VOICE(.AT3)` 368개, `SE(.PBD/.PHD)` 72개, `BGM(.AT3)` 31개, `PEFF(.TXT)` 5개, `ICON(.PNG)` 4개, `FONT` 3개.
- **`MAP/MAP01..11/M_*.FAT` + `.DAT`** (14쌍): 총 `1,046`개 엔트리 (`GIM` 904개, `GMO` 142개).

### 1.4 폰트 및 문자 인코딩 경로 (부분 확정 / 가설 분리)
- **확정**:
  - `BOOT.BIN`은 `sceLibFont`를 임포트하며, `PSP_GAME/USRDIR/module/libfont.prx` (`21,584`B)가 동봉되어 있다.
  - `BOOT.BIN` `.data`에 `libfont.prx`, `jis2ucs.bin`, `libfont Memory Pool`, `DFKanTeiRyuW6.pgf`, `CMN.FAT`, `CMN.DAT`, `FONT/` 문자열 참조가 존재한다.
  - `CMN.DAT` 선두 3개 엔트리:
    1. `FONT/JIS2UCS.BIN` (`131,072`B = `65,536 × uint16`, 비영 `7,769`개, JIS X 0208 → UCS-2 매핑, 예: `[0x3042] = 0x5B89` `'安'`)
    2. `FONT/UCS2JIS.BIN` (`131,072`B = `65,536 × uint16`, 비영 `7,766`개, UCS-2 → JIS X 0208 매핑, 예: `[0x3042] = 0x2422` `'あ'`)
    3. `FONT/DFKANTEIRYUW6.PGF` (`1,255,632`B, `PGF0` rev 2 ver 6, `DFKanTeiRyu-W6 Regular`, `charptr_len = 7,515` 글리프)
- **가설 (소비자 역공학 및 PoC로 검증 필요)**:
  - 게임 텍스트 렌더러가 Shift-JIS 문자열을 JIS X 0208 코드로 변환한 뒤 `FONT/JIS2UCS.BIN`으로 UCS-2 코드포인트를 조회하여 `sceLibFont`(`FONT/DFKANTEIRYUW6.PGF`)로 출력한다.
  - 만약 이 경로가 맞다면, (a) 한글을 포함한 PGF로 `DFKANTEIRYUW6.PGF`를 교체하고 (b) `JIS2UCS.BIN`에서 기존 JIS X 0208 2바이트 슬롯을 한글 UCS-2(`U+AC00..U+D7A3`)로 재매핑하는 것만으로 실행 코드의 Shift-JIS 파서를 건드리지 않고 한글(KS X 1001 2,350자 이상)을 출력할 수 있을 가능성이 높다.

---

## 2. 텍스트·자산 맵 및 초기 분량 (Text & Asset Map)

| asset_id | 위치 | 형식 / 인코딩 | 초기 분량 상태 | 비고 |
|---|---|---|---|---|
| `boot_sjis` | `PSP_GAME/SYSDIR/BOOT.BIN` (`.data` `0x183674..0x1B9430`) | 비압축 NUL 종단 Shift-JIS (`$e0`~`$e5`, `\n` 제어 토큰 관찰) | **추정(하한 후보)**: 1,660건 / 약 39,779자 | 직업명, UI, 도시락 레시피, 편지, 적 정보, 거점/이벤트 대사. 포인터 테이블 및 정확한 경계는 소비자 역공학 전 미확정. |
| `boot_utf8` | `PSP_GAME/SYSDIR/BOOT.BIN` (`.data` `0x17D4F4..0x1B0A00`) | 비압축 NUL 종단 UTF-8 (`$ec`, `$ed`, `\n` 관찰) | **추정(하한 후보)**: 36건 / 약 725자 | 메모리 스틱 / 세이브 데이터 유틸리티 안내 메시지. `sceUtilitySavedata` 소비자 확인 필요. |
| `map_overlays_sjis` | `PSP_GAME/USRDIR/MAP/MAP01..11/M_*.BIN` (14개) | `MWo3` 오버레이 내 비압축 Shift-JIS | **추정(하한 후보)**: 468건 (14개 합계) | 스테이지·보스 컷신 화자명 및 대사(`源さん`, `Ｄｒ．パラレル`, `白石サヤ`, `黒木氷介` 등). 소수 오탐 포함 가능. |
| `ssd_layouts` | `CMN.DAT` 내 `SSD/*.SSD` (1,188개) | `SSDD` 2D 레이아웃 | **텍스트 0건 확인** | Shift-JIS / UTF-8 텍스트 스캔 0건. |
| `gim_graphics` | `CMN.DAT` `GIM/*` (1,270개) + `MAP/*.DAT` `GIM/*` (904개) + `ICON/*.PNG` (4개) + `PSP_GAME/*.PNG` (3개) | PSP GIM (`MIG.00.1`) / PNG | **미확정(unresolved)** | 총 2,174개 GIM 중 타이틀·메뉴·스테이지명·컷인 등 베이크드 그래픽 텍스트 분모 선별 필요. |
| `pmf_videos` | `PSP_GAME/USRDIR/PSMF/*.pmf` (4개) + `ICON1.PMF` | PSP PSMF 동영상 | **미확정(unresolved)** | 오프닝/애니메이션/엔딩 자막·텍스트 포함 여부 추후 확인. |

---

## 3. 타당성 평가 및 리스크 / PoC 계획 (Feasibility & Risk Table)

**초기 판정**: **조건부 진행(Proceed conditionally)** — 비암호화 `BOOT.BIN`, 비압축 Shift-JIS 텍스트, 단순 `FAT`/`DAT` 아카이브, 표준 `sceLibFont` + `JIS2UCS.BIN` + `PGF0` 구조로 한글화 기술 타당성이 매우 높다. 아래 필수 PoC로 핵심 불확실성을 닫은 뒤 전체 추출·번역 단계로 진입한다.

| risk_id | 구분 | 불확실성 / 리스크 | 다음 판별 근거 (Next Diagnostic / PoC) | 대응 분기 |
|---|---|---|---|---|
| `R-01` | **필수 PoC** | `BOOT.BIN`을 비암호화 상태로 `EBOOT.BIN` 위치에 배치했을 때 PPSSPP(및 CFW PSP)에서 정상 부팅·동작하는지, `BOOT.BIN`이 복호화된 `EBOOT.BIN`과 동등한지 미확인 | **실행·빌드 PoC**: `BOOT.BIN`을 `EBOOT.BIN`으로 교체하고(또는 동일 크기 패치) PPSSPP(`H:\ppsspp\PPSSPPHeadless.exe` / `PPSSPPWindows64.exe`)로 타이틀·인게임 진입 검증 | 불일치 시 `EBOOT.BIN` 복호화(PRXdecrypter/PPSSPP 덤프)로 기준선 교체 |
| `R-02` | **필수 PoC** | `JIS2UCS.BIN` + `DFKANTEIRYUW6.PGF` 경로가 실제로 게임 내 대사·UI 렌더링에 소비되는지, 한글 PGF 교체 및 `JIS2UCS.BIN` 재매핑으로 한글이 깨지지 않고 출력되는지 미확인 | **가시성/대표 E2E PoC**: `BOOT.BIN`의 Shift-JIS→JIS→`JIS2UCS.BIN`→`sceFont` 소비 경로 확인 후, 한글 PGF + `JIS2UCS.BIN` 매핑 + 대표 1개 문자열 패치를 `CMN.DAT`/`EBOOT.BIN`에 적용해 PPSSPP 화면 캡처로 확인 | `DFKANTEIRYUW6.PGF` 크기 변화 시 `CMN.FAT`/`CMN.DAT` 재패킹 및 ISO LBA 갱신 |
| `R-03` | **필수 조사** | `BOOT.BIN` 및 `M_*.BIN`의 문자열 포인터 테이블·고정 슬롯 여부·재배치 가능 공간 미확인 | `BOOT.BIN`과 `M_01_01_02.BIN`에서 대표 문자열의 참조 포인터를 역추적하여 고정 버퍼인지, 포인터 재배치 가능한지 확인 | 인라인 크기 초과 시 `.data` 말미 확장 또는 `MWo3` 섹션 여유 공간/포인터 재배치 설계 |
| `R-04` | **조건부 조사** | `BOOT.BIN`의 36개 UTF-8 세이브 메시지가 `JIS2UCS.BIN`을 거치는지, 시스템 폰트(`flash0:/font/kr0.pgf` 등)를 쓰는지 미확인 | `0x1B01F0` 참조 코드 확인 및 세이브 화면 런타임 테스트 | `sceUtilitySavedata` 직접 소비 시 표준 UTF-8 한글 그대로 적용 가능 |
| `R-05` | **조건부 조사** | 2,174개 `GIM` 텍스처 중 한글화가 필요한 그래픽 텍스트(메뉴, 타이틀, 컷인 등)의 실제 분모 미확정 | `Tools/GimConv` 또는 Python GIM 파서로 썸네일/분류하여 그래픽 텍스트 카탈로그 작성 | 텍스트 포함 GIM만 선별하여 그래픽 번역 파이프라인 편입 |
| `R-06` | **조건부 조사** | `CMN.FAT`/`CMN.DAT` 및 ISO 재구성 왕복(round-trip) 검증 미완료 | 변경 없는 `FAT`/`DAT` 및 ISO 재구성 스크립트 작성 후 바이트/소비자 동등성 검증 | 동일 크기 인플레이스 치환 vs 전체 ISO 리빌드(UMDGen/Python) 중 결정 |

---

## 4. 권장 다음 단계

1. **소비자 확인 (`R-02`, `R-03`)**: `BOOT.BIN`에서 `jis2ucs.bin`과 `DFKanTeiRyuW6.pgf` 로딩/변환 루틴, 그리고 타이틀·메뉴/첫 대화 문자열의 포인터 구조를 확인한다.
2. **가시성 PoC (`R-01`, `R-02`)**: `BOOT.BIN` 기반 부팅 + 한글 PGF(`FONT/DFKANTEIRYUW6.PGF`) + `JIS2UCS.BIN` 매핑으로 실제 PPSSPP 화면에 한글 문자열 1건이 정상 출력되는지 검증한다.
