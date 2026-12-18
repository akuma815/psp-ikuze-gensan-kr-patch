# 가시성 PoC 결정 기록 (`POC-VIS-001`)

> 작성일: 2026-12-18  
> 판정: **PASS (가시성 및 `BOOT.BIN` + `CMN.FAT/DAT` + `JIS2UCS.BIN` + `PGF0` 단일 경로)**  
> 검증 대상 리스크: `R-01` (비암호화 `BOOT.BIN` 부팅), `R-02` (`JIS2UCS.BIN` + `DFKANTEIRYUW6.PGF` 한글 출력)

---

## 1. 기준선 및 검증 대상

- **원본 기준선**: `original/Ikuze! Gen-san - Yuuyake Daiku Monogatari (Korea).iso` (`ULJS-00141` v1.01, `237,273,088`B, SHA-256 `7997291EC677FFC1B2E77871B0533373989C7E7CBD20FF8CA2BDD0681E81E6C7`)
- **PoC 산출물**: `build/poc_visibility.iso` (`311,175,168`B, SHA-256 `47B47781C8148DED3E28CF6D2E9CBC9AE05ED7949D4AD628DD762B84F9165E6D`)
- **생성 스크립트**: [build_poc_visibility.py](../workspace/scripts/build_poc_visibility.py)
- **실행 환경**: PPSSPP v2.0.1 (`H:\ppsspp\PPSSPPHeadless.exe`, `H:\ppsspp\PPSSPPWindows64.exe`)
- **임시 글리프 소스**: `H:\ppsspp\assets\flash0\font\kr0.pgf` (`1,641,624`B, `PGF0`) — **가시성 검증 전용 임시 폰트이며 배포용 폰트가 아니다.**

## 2. 역공학으로 확인된 소비 경로

1. `BOOT.BIN`은 Sony PSP SDK 표준 `sceCcc` (`0x08959460` `sceCccSetTable`, `0x089594C0` `sceCccIsValidJIS208`, `0x08959580` `sceCccIsValidSJIS`)와 `sceLibFont` (`libfont.prx`, `sceFontOpenUserMemory`, `sceFontGetCharGlyphImage`)를 사용한다.
2. 문자열(Shift-JIS) → `sceCcc`로 JIS X 0208 코드 변환 → `CMN.DAT` 내 `FONT/JIS2UCS.BIN` 조회로 UCS-2 코드포인트 획득 → `sceLibFont`로 `FONT/DFKANTEIRYUW6.PGF`에서 글리프 렌더링.
3. JIS X 0208 1·2수준 한자 영역 중 25행(`0x3021..0x487E`, 25 × 94 = **2,350 슬롯**)을 KS X 1001 완성형 한글 2,350자(`U+AC00..U+D7A3`)로 `JIS2UCS.BIN`에 재매핑하면 **실행 코드의 Shift-JIS 파서 수정 없이** 모든 KS X 1001 한글을 통과시킬 수 있다.

## 3. 검증 증거

- **부팅 및 폰트 로드 로그**: `qa/logs/poc_visibility_boot.log`
  - `Loading disc0:/PSP_GAME/SYSDIR/EBOOT.BIN...` (비암호화 `BOOT.BIN`을 `EBOOT.BIN` 위치에 배치해 정상 부팅)
  - `0=sceIoGetstat(disc0:/PSP_GAME/USRDIR/CMN.DAT, ...): sector = 0001c490` (ISO 말미에 재배치된 `CMN.DAT` 정상 인식)
  - `088201ac=sceFontOpenUserMemory(08820160, 08fb8880, 00190c98, 09fff418[00000000])` (`1,641,624`B `kr0.pgf` 에러 `0`으로 정상 로드)
- **실화면 스크린샷**:
  - `qa/screenshots/poc_visibility_pass_mid.png` — 상단 헤더 `난이도선택`, 하단 설명창 3줄(`「중급자」용 모드입니다` / `장인의 실력을 시험하기에` / `딱 좋은 모드입니다`) 정상 출력, 줄바꿈(`\n`)·문장부호(`「」`)·주변 UI 정상.
  - `qa/screenshots/poc_visibility_pass_beginner.png` — 하단 잠금 안내(`이 난이도는 현재 선택 불가`) 정상 출력.

## 4. 증명된 범위와 증명되지 않은 범위

### 증명됨
- `R-01`: 비암호화 `BOOT.BIN`을 `EBOOT.BIN`에 배치한 패치 ISO가 PPSSPP에서 정상 부팅·메뉴 진입한다.
- `R-02`: `CMN.FAT` 엔트리 갱신 + `CMN.DAT` 확장(ISO 말미 재배치) + `JIS2UCS.BIN` 2,350자 재매핑 + `PGF0` 교체를 통해 `BOOT.BIN` Shift-JIS 문자열이 실제 게임 UI에 한글로 정상 렌더링된다.
- 부수 발견 1: `BOOT.BIN` 내 난이도 선택 UI 문자열은 3개 사본(`0x18AAB4..`, `0x19601C..`, `0x196D50..`)으로 중복 저장되어 있다.
- 부수 발견 2: 난이도 버튼(`新入り`, `職人`, `匠`, `人間国宝`)과 하단 조작 안내(`選択`, `決定`)는 `sceLibFont` 텍스트가 아니라 **베이크드 `GIM` 그래픽**이다.

### 아직 증명되지 않음 (후속 작업 필요)
- **배포용 폰트 선정 및 PGF 생성**: 본 PoC는 `kr0.pgf`를 임시로 사용했으며, 실제 패치에는 라이선스가 확인된 한글 TTF(`Font/` 내 후보 등)로 `PGF0`를 생성해야 한다.
- **`BOOT.BIN` 포인터 재배치 및 전체 텍스트 분모**: 현재 PoC는 원문 길이 이내 인플레이스 치환만 수행했다. 원문보다 긴 한국어 번역을 수용하기 위한 `.data` 포인터 테이블 전수 추출 및 재배치 영역 설계가 필요하다(`R-03`).
- **`MAP/M_*.BIN` (14개 `MWo3` 오버레이)**: 스테이지 컷신 대사의 포인터 구조 및 런타임 출력은 별도 검증 필요.
- **UTF-8 세이브 메시지(36건)**: `sceUtilitySavedata` 소비자 경로 확인 필요(`R-04`).
- **그래픽 텍스트(`GIM`)**: 총 2,174개 GIM 중 UI/메뉴/타이틀 그래픽 텍스트 카탈로그 및 교체 검증 필요(`R-05`).
- **실기(CFW PSP) 호환성**: PPSSPP에서만 확인했으며, 실기 테스트는 미수행.
