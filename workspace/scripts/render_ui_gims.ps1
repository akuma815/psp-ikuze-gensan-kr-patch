# Batch-render UV-exact Korean UI GIM PNGs using HancomMalangMalang-Bold.ttf
Add-Type -AssemblyName System.Drawing
$fontFile = "G:\Downloads\Korean Traslate Project\Font\HancomMalangMalang-Bold.ttf"
$pfc = New-Object System.Drawing.Text.PrivateFontCollection
$pfc.AddFontFile($fontFile)
$ff = $pfc.Families[0]

$origDir = "G:\Downloads\Korean Traslate Project\Games\Ikuze Gen-san - Yuuyake Daiku Monogatari\work\gim_survey\png_08xxx"
$outDir  = "G:\Downloads\Korean Traslate Project\Games\Ikuze Gen-san - Yuuyake Daiku Monogatari\workspace\graphics\rendered"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

function Draw-Label($g, [string]$text, [float]$x, [float]$y, [float]$w, [float]$h, [float]$outline=2.6, [string]$align="center", $fillBrush=$null, $outColor=$null) {
  if ($null -eq $fillBrush) { $fillBrush = [System.Drawing.Brushes]::White }
  if ($null -eq $outColor)  { $outColor  = [System.Drawing.Color]::Black }
  $sf = New-Object System.Drawing.StringFormat
  $sf.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap
  $em = $h * 0.85
  $path = $null
  $padW = [Math]::Max($outline + 1.0, 2.0)
  $padH = [Math]::Max($outline + 0.5, 1.5)
  for ($try = 0; $try -lt 14; $try++) {
    if ($path) { $path.Dispose() }
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddString($text, $ff, [int][System.Drawing.FontStyle]::Bold, $em, (New-Object System.Drawing.PointF(0, 0)), $sf)
    $b = $path.GetBounds()
    if ($b.Width -le ($w - $padW) -and $b.Height -le ($h - $padH)) { break }
    $scale = [Math]::Min(($w - $padW) / [Math]::Max($b.Width, 1.0), ($h - $padH) / [Math]::Max($b.Height, 1.0))
    $em = $em * [Math]::Min($scale, 0.92)
  }
  $b = $path.GetBounds()
  if ($align -eq "left") {
    $dx = $x + ($outline / 2.0) + 0.5 - $b.Left
  } else {
    $dx = $x + ($w - $b.Width) / 2.0 - $b.Left
  }
  $dy = $y + ($h - $b.Height) / 2.0 - $b.Top
  $m = New-Object System.Drawing.Drawing2D.Matrix
  $m.Translate($dx, $dy)
  $path.Transform($m)
  if ($outline -gt 0.1) {
    $pen = New-Object System.Drawing.Pen($outColor, $outline)
    $pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $g.DrawPath($pen, $path)
    $pen.Dispose()
  }
  $g.FillPath($fillBrush, $path)
  $m.Dispose(); $path.Dispose(); $sf.Dispose()
}

function New-Canvas([int]$w, [int]$h) {
  $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
  $g.Clear([System.Drawing.Color]::Transparent)
  return @($bmp, $g)
}

function Draw-FixedLabel($g, [string]$text, [float]$x, [float]$y, [float]$w, [float]$h, [float]$em, [float]$outline=2.2, [string]$align="center") {
  $sf = New-Object System.Drawing.StringFormat
  $sf.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap
  $curEm = $em
  $path = $null
  $padW = [Math]::Max($outline + 1.0, 2.0)
  $padH = [Math]::Max($outline + 0.5, 1.5)
  for ($try = 0; $try -lt 10; $try++) {
    if ($path) { $path.Dispose() }
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddString($text, $ff, [int][System.Drawing.FontStyle]::Bold, $curEm, (New-Object System.Drawing.PointF(0, 0)), $sf)
    $b = $path.GetBounds()
    if ($b.Width -le ($w - $padW) -and $b.Height -le ($h - $padH)) { break }
    $curEm = $curEm * 0.92
  }
  $b = $path.GetBounds()
  if ($align -eq "left") { $dx = $x + ($outline / 2.0) + 0.5 - $b.Left } else { $dx = $x + ($w - $b.Width) / 2.0 - $b.Left }
  $dy = $y + ($h - $b.Height) / 2.0 - $b.Top
  $m = New-Object System.Drawing.Drawing2D.Matrix
  $m.Translate($dx, $dy)
  $path.Transform($m)
  $pen = New-Object System.Drawing.Pen([System.Drawing.Color]::Black, $outline)
  $pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
  $g.DrawPath($pen, $path)
  $g.FillPath([System.Drawing.Brushes]::White, $path)
  $pen.Dispose(); $m.Dispose(); $path.Dispose(); $sf.Dispose()
}

# 1. 08105 (192x168) Pause / Game Over menu (exact SSD/PAUSE_MENU_MOJI.SSD UV boxes + UNIFORM font size em=12.8!)
$c = New-Canvas 192 168; $bmp = $c[0]; $g = $c[1]
$r105 = @(
  @("게임 계속", 0, 0, 88, 18),
  @("옵션", 0, 18, 80, 18),
  @("조작 설명", 0, 36, 61, 18),
  @("다시하기", 0, 54, 46, 18),
  @("이어하기", 0, 72, 102, 18),
  @("저장한 곳에서 다시하기", 0, 90, 188, 18),
  @("타이틀로 돌아가기", 0, 108, 128, 18),
  @("통신 메뉴로 돌아가기", 0, 126, 145, 18),
  @("크레딧:", 0, 144, 84, 18),
  @("프리", 104, 144, 46, 18)
)
foreach ($r in $r105) { Draw-FixedLabel $g $r[0] $r[1] $r[2] $r[3] $r[4] 12.8 2.2 "center" }
$bmp.Save("$outDir\08105_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

# 2. 08108 (128x256) Hub menu (8 rows x 32px, using bottom row y=224..256 as blank wood clean plate!)
$orig108 = [System.Drawing.Bitmap]::FromFile("$origDir\08108.png")
$c = New-Canvas 128 256; $bmp = $c[0]; $g = $c[1]
$blankRect = New-Object System.Drawing.Rectangle(0, 224, 128, 32)
for ($i = 0; $i -lt 8; $i++) {
  $dstRect = New-Object System.Drawing.Rectangle(0, ($i * 32), 128, 32)
  $g.DrawImage($orig108, $dstRect, $blankRect, [System.Drawing.GraphicsUnit]::Pixel)
}
$labels108 = @("이동", "직업", "상태", "창고", "저장", "옵션", "타이틀로")
for ($i = 0; $i -lt $labels108.Count; $i++) {
  Draw-Label $g $labels108[$i] 8 ($i * 32 + 3) 112 26 3.4 "center"
}
$bmp.Save("$outDir\08108_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose(); $orig108.Dispose()

# 3. 08112 (104x320) Bottom button legend (20 rows x 16px, left-aligned)
$c = New-Canvas 104 320; $bmp = $c[0]; $g = $c[1]
$labels112 = @(
  "선택", "결정", "취소", "뒤로", "다음",
  "지역 선택", "동작 확인", "페이지 선택", "다음 페이지", "이전 페이지",
  "성적 화면으로", "난이도 전환", "건너뛰기", "레시피 확인", "항목 선택",
  "버튼 변경", "회전", "편지 보기", "체험판 메뉴로", "식재료 확인"
)
for ($i = 0; $i -lt $labels112.Count; $i++) {
  Draw-Label $g $labels112[$i] 1 ($i * 16) 102 15 2.0 "left"
}
$bmp.Save("$outDir\08112_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

# 4. 08122 (144x112) Loading screen (preserve tanuki & bar y=24..112, replace y=0..24)
$orig122 = [System.Drawing.Bitmap]::FromFile("$origDir\08122.png")
$c = New-Canvas 144 112; $bmp = $c[0]; $g = $c[1]
$g.DrawImage($orig122, (New-Object System.Drawing.Rectangle(0, 24, 144, 88)), (New-Object System.Drawing.Rectangle(0, 24, 144, 88)), [System.Drawing.GraphicsUnit]::Pixel)
Draw-Label $g "불러오는 중..." 2 1 140 22 2.6 "center"
$bmp.Save("$outDir\08122_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose(); $orig122.Dispose()

# 5. 08148 (112x288) Job/character labels (11 centered rows)
$c = New-Canvas 112 288; $bmp = $c[0]; $g = $c[1]
$r148 = @(
  @("목수", 1, 24),
  @("초밥 요리사", 27, 24),
  @("4번 3루수", 53, 24),
  @("잠수부", 79, 24),
  @("DJ", 105, 22),
  @("만담가", 130, 26),
  @("허무승", 157, 25),
  @("보디가드", 183, 25),
  @("칸나 양", 209, 24),
  @("미카", 235, 24),
  @("???", 262, 23)
)
foreach ($r in $r148) { Draw-Label $g $r[0] 4 $r[1] 104 $r[2] 3.0 "center" }
$bmp.Save("$outDir\08148_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

# 6. 08292 (128x112) Best score/time/kills + 4 difficulties
$c = New-Canvas 128 112; $bmp = $c[0]; $g = $c[1]
Draw-Label $g "최고 점수" 8 2 112 21 2.8 "center"
Draw-Label $g "최고 기록" 8 26 112 21 2.8 "center"
Draw-Label $g "최다 격파" 8 50 112 21 2.8 "center"
Draw-Label $g "풋내기" 1 73 46 18 2.4 "center"
Draw-Label $g "장인" 52 73 36 18 2.4 "center"
Draw-Label $g "명장" 94 73 32 18 2.4 "center"
Draw-Label $g "인간문화재" 1 93 68 18 2.4 "left"
$bmp.Save("$outDir\08292_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

# 7. 08600 (88x64) Bento cooking labels
$c = New-Canvas 88 64; $bmp = $c[0]; $g = $c[1]
Draw-Label $g "식재료" 1 0 42 20 2.5 "left"
Draw-Label $g "완성 예상 도시락" 0 21 88 18 2.2 "left"
Draw-Label $g "조리 중..." 1 40 84 23 2.6 "left"
$bmp.Save("$outDir\08600_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

# 8. 08754 (288x48) Kuromoku district list header
$c = New-Canvas 288 48; $bmp = $c[0]; $g = $c[1]
Draw-Label $g "쿠로모쿠파 배치 지구 목록" 6 2 276 25 3.0 "center"
Draw-Label $g "조사율:" 1 28 62 20 2.4 "left"
$grayBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 195, 200, 205))
Draw-Label $g "불러오는 중..." 66 30 78 16 0.0 "left" $grayBrush
$grayBrush.Dispose()
$bmp.Save("$outDir\08754_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

Write-Output "Rendered 8 core UI GIM PNGs successfully."
