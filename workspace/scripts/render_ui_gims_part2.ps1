# Process generated banners (08103, 08107, 08755) + render remaining UI atlases (08042, 08047, 08053, 08054, 08150, 08115, 08124)
Add-Type -AssemblyName System.Drawing
$fontFile = "G:\Downloads\Korean Traslate Project\Font\HancomMalangMalang-Bold.ttf"
$pfc = New-Object System.Drawing.Text.PrivateFontCollection
$pfc.AddFontFile($fontFile)
$ff = $pfc.Families[0]

$origDir = "G:\Downloads\Korean Traslate Project\Games\Ikuze Gen-san - Yuuyake Daiku Monogatari\work\gim_survey\png_08xxx"
$outDir  = "G:\Downloads\Korean Traslate Project\Games\Ikuze Gen-san - Yuuyake Daiku Monogatari\workspace\graphics\rendered"
$genDir  = "G:\Downloads\Korean Traslate Project\Games\Ikuze Gen-san - Yuuyake Daiku Monogatari\workspace\graphics\generated"
New-Item -ItemType Directory -Force -Path $outDir, $genDir | Out-Null

function Key-And-Fit([string]$srcJpg, [string]$keyMode, [int]$tw, [int]$th, [int]$boxX, [int]$boxY, [int]$boxW, [int]$boxH, $dstBmp) {
  $src = New-Object System.Drawing.Bitmap($srcJpg)
  $w = $src.Width; $h = $src.Height
  $argb = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
  $rect = New-Object System.Drawing.Rectangle(0, 0, $w, $h)
  $sData = $src.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
  $dData = $argb.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::WriteOnly, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
  $bytes = New-Object byte[] ($w * $h * 4)
  [System.Runtime.InteropServices.Marshal]::Copy($sData.Scan0, $bytes, 0, $bytes.Length)

  $minX = $w; $minY = $h; $maxX = 0; $maxY = 0
  for ($y = 0; $y -lt $h; $y++) {
    $rowOff = $y * $w * 4
    for ($x = 0; $x -lt $w; $x++) {
      $i = $rowOff + $x * 4
      $b = [int]$bytes[$i]; $g = [int]$bytes[$i+1]; $r = [int]$bytes[$i+2]
      if ($keyMode -eq "magenta") {
        $dist = [Math]::Min($r, $b) - $g
      } else {
        $dist = $g - [Math]::Max($r, $b)
      }
      if ($dist -gt 130) {
        $bytes[$i] = 0; $bytes[$i+1] = 0; $bytes[$i+2] = 0; $bytes[$i+3] = 0
      } elseif ($dist -gt 50) {
        $alpha = [int](255.0 * (130.0 - $dist) / 80.0)
        if ($alpha -lt 0) { $alpha = 0 }; if ($alpha -gt 255) { $alpha = 255 }
        if ($keyMode -eq "magenta") {
          $nr = [Math]::Min($r, [Math]::Max($g, 200)); $nb = [Math]::Min($b, [Math]::Max($g, 200))
          $bytes[$i] = [byte]$nb; $bytes[$i+2] = [byte]$nr
        } else {
          $ng = [Math]::Min($g, [Math]::Max($r, $b))
          $bytes[$i+1] = [byte]$ng
        }
        $bytes[$i+3] = [byte]$alpha
        if ($alpha -gt 40) {
          if ($x -lt $minX) { $minX = $x }; if ($x -gt $maxX) { $maxX = $x }
          if ($y -lt $minY) { $minY = $y }; if ($y -gt $maxY) { $maxY = $y }
        }
      } else {
        $bytes[$i+3] = 255
        if ($x -lt $minX) { $minX = $x }; if ($x -gt $maxX) { $maxX = $x }
        if ($y -lt $minY) { $minY = $y }; if ($y -gt $maxY) { $maxY = $y }
      }
    }
  }
  [System.Runtime.InteropServices.Marshal]::Copy($bytes, 0, $dData.Scan0, $bytes.Length)
  $src.UnlockBits($sData); $argb.UnlockBits($dData); $src.Dispose()

  $cw = [Math]::Max($maxX - $minX + 1, 1); $ch = [Math]::Max($maxY - $minY + 1, 1)
  $og = [System.Drawing.Graphics]::FromImage($dstBmp)
  $og.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $og.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
  $scale = [Math]::Min(($boxW - 2.0) / $cw, ($boxH - 2.0) / $ch)
  $dw = [int][Math]::Round($cw * $scale); $dh = [int][Math]::Round($ch * $scale)
  $dx = $boxX + [int](($boxW - $dw) / 2); $dy = $boxY + [int](($boxH - $dh) / 2)
  $og.DrawImage($argb, (New-Object System.Drawing.Rectangle($dx, $dy, $dw, $dh)), (New-Object System.Drawing.Rectangle($minX, $minY, $cw, $ch)), [System.Drawing.GraphicsUnit]::Pixel)
  $og.Dispose(); $argb.Dispose()
}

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
  if ($align -eq "left") { $dx = $x + ($outline / 2.0) + 0.5 - $b.Left } else { $dx = $x + ($w - $b.Width) / 2.0 - $b.Left }
  $dy = $y + ($h - $b.Height) / 2.0 - $b.Top
  $m = New-Object System.Drawing.Drawing2D.Matrix
  $m.Translate($dx, $dy)
  $path.Transform($m)
  if ($outline -gt 0.1) {
    $pen = New-Object System.Drawing.Pen($outColor, $outline)
    $pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $g.DrawPath($pen, $path); $pen.Dispose()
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

# === A. Generated banners ===
# 1. 08103 (144x56): preserve bottom-right red fade bar (y=34..56) from original, place generated '시간 초과!' in y=0..33
$orig103 = [System.Drawing.Bitmap]::FromFile("$origDir\08103.png")
$c = New-Canvas 144 56; $bmp = $c[0]; $g = $c[1]
$g.DrawImage($orig103, (New-Object System.Drawing.Rectangle(0, 34, 144, 22)), (New-Object System.Drawing.Rectangle(0, 34, 144, 22)), [System.Drawing.GraphicsUnit]::Pixel)
$g.Dispose(); $orig103.Dispose()
$src103 = "C:\Users\Administrator\.gemini\antigravity\brain\69af3aa8-3c59-407c-908f-945a96b07143\08103_kr_time_over_1797567770234.jpg"
Copy-Item -Force $src103 "$genDir\08103_ko_raw.jpg"
Key-And-Fit $src103 "magenta" 144 56 0 0 144 33 $bmp
$bmp.Save("$outDir\08103_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()

# 2. 08107 (216x56): Paired with SSD/GAMEOVER.SSD patch so 4 glyphs at u=0,48,96,144 (48x55 each)
# render symmetrically at screen positions 2,3 (게임) and 5,6 (오버), with positions 1,4,7 hidden!
$c = New-Canvas 216 56; $bmp = $c[0]; $g = $c[1]
Draw-Label $g "게" 2 3 44 50 5.0 "center"
Draw-Label $g "임" 50 3 44 50 5.0 "center"
Draw-Label $g "오" 98 3 44 50 5.0 "center"
Draw-Label $g "버" 146 3 44 50 5.0 "center"
$bmp.Save("$outDir\08107_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

# 3. 08755 (216x88): generated '조사 중' red stamp
$c = New-Canvas 216 88; $bmp = $c[0]; $c[1].Dispose()
$src755 = "C:\Users\Administrator\.gemini\antigravity\brain\69af3aa8-3c59-407c-908f-945a96b07143\stamp_josa_jung_1797567787824.jpg"
Copy-Item -Force $src755 "$genDir\08755_ko_raw.jpg"
Key-And-Fit $src755 "green" 216 88 2 2 212 84 $bmp
$bmp.Save("$outDir\08755_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()

# === B. Remaining UI Atlases ===
# 4. 08042 (200x112): preserve wood bar (y=48..84) and dark square (x=134..164, y=0..24) from original
$orig42 = [System.Drawing.Bitmap]::FromFile("$origDir\08042.png")
$c = New-Canvas 200 112; $bmp = $c[0]; $g = $c[1]
$g.DrawImage($orig42, (New-Object System.Drawing.Rectangle(130, 0, 70, 26)), (New-Object System.Drawing.Rectangle(130, 0, 70, 26)), [System.Drawing.GraphicsUnit]::Pixel)
$g.DrawImage($orig42, (New-Object System.Drawing.Rectangle(0, 48, 200, 38)), (New-Object System.Drawing.Rectangle(0, 48, 200, 38)), [System.Drawing.GraphicsUnit]::Pixel)
Draw-Label $g "기념품" 2 1 68 23 2.8 "left"
Draw-Label $g "쿠로모쿠파 개인정보" 2 25 168 23 2.8 "left"
Draw-Label $g "감사 편지 목록" 2 88 156 23 2.8 "left"
$bmp.Save("$outDir\08042_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose(); $orig42.Dispose()

# 5. 08047 (224x80): preserve top wood bar + gray box (y=0..40), yellow arrow & +-> (x=140..224, y=40..62), dark square (x=204..224, y=62..80)
$orig47 = [System.Drawing.Bitmap]::FromFile("$origDir\08047.png")
$c = New-Canvas 224 80; $bmp = $c[0]; $g = $c[1]
$g.DrawImage($orig47, (New-Object System.Drawing.Rectangle(0, 0, 224, 40)), (New-Object System.Drawing.Rectangle(0, 0, 224, 40)), [System.Drawing.GraphicsUnit]::Pixel)
$g.DrawImage($orig47, (New-Object System.Drawing.Rectangle(140, 40, 84, 22)), (New-Object System.Drawing.Rectangle(140, 40, 84, 22)), [System.Drawing.GraphicsUnit]::Pixel)
$g.DrawImage($orig47, (New-Object System.Drawing.Rectangle(204, 62, 20, 18)), (New-Object System.Drawing.Rectangle(204, 62, 20, 18)), [System.Drawing.GraphicsUnit]::Pixel)
Draw-Label $g "좌우 이동" 1 42 58 16 2.2 "center"
Draw-Label $g "특수기" 64 42 50 16 2.2 "center"
Draw-Label $g "엎드리기" 1 63 44 16 2.0 "center"
Draw-Label $g "일시정지 메뉴" 65 63 90 16 2.2 "center"
Draw-Label $g "이동" 169 64 30 15 2.2 "center"
$bmp.Save("$outDir\08047_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose(); $orig47.Dispose()

# 6. 08053 (128x160): preserve bottom-right green/pink bars (x=80..128, y=110..160)
$orig53 = [System.Drawing.Bitmap]::FromFile("$origDir\08053.png")
$c = New-Canvas 128 160; $bmp = $c[0]; $g = $c[1]
$g.DrawImage($orig53, (New-Object System.Drawing.Rectangle(80, 110, 48, 50)), (New-Object System.Drawing.Rectangle(80, 110, 48, 50)), [System.Drawing.GraphicsUnit]::Pixel)
Draw-Label $g "적" 1 2 24 22 2.4 "left"
Draw-Label $g "아이템·인정 말풍선" 1 26 126 22 2.2 "left"
Draw-Label $g "선행 포인트" 1 50 86 22 2.4 "left"
Draw-Label $g "합류 지점 선착" 1 74 86 22 2.2 "left"
Draw-Label $g "미스 페널티" 1 98 82 22 2.2 "left"
Draw-Label $g "합계" 1 122 44 22 2.4 "left"
Draw-Label $g "호스트" 90 72 37 16 2.0 "center" ([System.Drawing.Brushes]::White) ([System.Drawing.Color]::FromArgb(255, 190, 20, 20))
Draw-Label $g "게스트" 90 90 37 16 2.0 "center" ([System.Drawing.Brushes]::White) ([System.Drawing.Color]::FromArgb(255, 20, 70, 190))
$bmp.Save("$outDir\08053_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose(); $orig53.Dispose()

# 7. 08054 (144x72): Thank-you letter stats header
$c = New-Canvas 144 72; $bmp = $c[0]; $g = $c[1]
Draw-Label $g "고민 해결률:" 2 2 140 21 2.6 "left"
Draw-Label $g "스테이지" 3 24 58 16 2.2 "left"
Draw-Label $g "보낸 사람" 6 41 56 15 2.2 "left"
Draw-Label $g "해결 시 직업" 2 56 76 16 2.2 "left"
$bmp.Save("$outDir\08054_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

# 8. 08150 (96x240): Adhoc multiplayer menu labels
$c = New-Canvas 96 240; $bmp = $c[0]; $g = $c[1]
Draw-Label $g "협력 플레이" 2 1 92 22 2.6 "center"
Draw-Label $g "대전 플레이" 2 25 92 22 2.6 "center"
Draw-Label $g "난이도" 2 49 48 16 2.0 "left"
Draw-Label $g "풋내기" 2 66 44 17 2.2 "left"
Draw-Label $g "장인" 54 66 38 17 2.2 "left"
Draw-Label $g "명장" 2 84 26 17 2.2 "left"
Draw-Label $g "인간문화재" 30 84 64 17 2.2 "left"
Draw-Label $g "호스트" 4 102 38 14 1.8 "center"
Draw-Label $g "게스트" 44 102 38 14 1.8 "center"
Draw-Label $g ":" 84 102 10 14 1.8 "center"
Draw-Label $g "처음부터" 2 118 92 22 2.6 "center"
Draw-Label $g "이어하기" 2 142 92 22 2.6 "center"
Draw-Label $g "스테이지 선택" 1 166 94 22 2.4 "center"
Draw-Label $g "호스트" 10 190 76 23 2.8 "center"
Draw-Label $g "게스트" 10 215 76 23 2.8 "center"
$bmp.Save("$outDir\08150_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

# 9. 08115 (216x128): preserve '1 2 3' (y=0..64) from original, replace 'スタート!' (y=64..128) with '시작!'
$orig115 = [System.Drawing.Bitmap]::FromFile("$origDir\08115.png")
$c = New-Canvas 216 128; $bmp = $c[0]; $g = $c[1]
$g.DrawImage($orig115, (New-Object System.Drawing.Rectangle(0, 0, 216, 64)), (New-Object System.Drawing.Rectangle(0, 0, 216, 64)), [System.Drawing.GraphicsUnit]::Pixel)
Draw-Label $g "시작!" 10 66 196 58 5.0 "center"
$bmp.Save("$outDir\08115_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose(); $orig115.Dispose()

# 10. 08124 (256x256): 4 battle/race callout banners (64px each)
$c = New-Canvas 256 256; $bmp = $c[0]; $g = $c[1]
Draw-Label $g "가자!" 10 6 236 52 5.0 "center"
Draw-Label $g "해냈어!" 10 70 236 52 5.0 "center"
Draw-Label $g "졌어..." 10 134 236 52 5.0 "center"
Draw-Label $g "무승부" 10 198 236 52 5.0 "center"
$bmp.Save("$outDir\08124_ko.png", [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()

Write-Output "Processed 3 generated banners + rendered 7 additional UI GIM PNGs."
