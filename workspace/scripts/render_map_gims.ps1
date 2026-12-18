# Render 21 Korean stage 3D background sign/prop GIMs into workspace/graphics/rendered_map/<hash>.png
# Uses HancomMalangMalang-Bold.ttf (bitmap-baked).
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$root = 'G:\Downloads\Korean Traslate Project\Games\Ikuze Gen-san - Yuuyake Daiku Monogatari'
$srcDir = Join-Path $root 'work\map_gims'
$outDir = Join-Path $root 'workspace\graphics\rendered_map'
if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
$idx = Get-Content (Join-Path $root 'workspace\analysis\map_gims_index.json') -Raw | ConvertFrom-Json

$pfc = New-Object System.Drawing.Text.PrivateFontCollection
$pfc.AddFontFile('G:\Downloads\Korean Traslate Project\Font\HancomMalangMalang-Bold.ttf')
$fam = $pfc.Families[0]

function Draw-SignText(
    [System.Drawing.Graphics]$g,
    [string]$text,
    [float]$x, [float]$y, [float]$w, [float]$h,
    [float]$em,
    [System.Drawing.Color]$fillColor,
    [System.Drawing.Color]$strokeColor,
    [float]$strokeWidth = 0,
    [bool]$vertical = $false
) {
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    if ($vertical) {
        $sf.FormatFlags = [System.Drawing.StringFormatFlags]::DirectionVertical -bor [System.Drawing.StringFormatFlags]::NoWrap
    } else {
        $sf.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap
    }

    $testFont = New-Object System.Drawing.Font($fam, $em, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $sz = $g.MeasureString($text, $testFont, 1000, $sf)
    $testFont.Dispose()
    $useEm = $em
    if (-not $vertical -and $sz.Width -gt ($w - 1)) {
        $useEm = [math]::Max(5.5, $em * (($w - 1) / $sz.Width))
    } elseif ($vertical -and $sz.Height -gt ($h - 1)) {
        $useEm = [math]::Max(5.5, $em * (($h - 1) / $sz.Height))
    }

    $gp = New-Object System.Drawing.Drawing2D.GraphicsPath
    $rect = New-Object System.Drawing.RectangleF($x, $y, $w, $h)
    $gp.AddString($text, $fam, [int][System.Drawing.FontStyle]::Bold, $useEm, $rect, $sf)
    if ($strokeWidth -gt 0) {
        $pen = New-Object System.Drawing.Pen($strokeColor, $strokeWidth)
        $pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
        $g.DrawPath($pen, $gp)
        $pen.Dispose()
    }
    $br = New-Object System.Drawing.SolidBrush($fillColor)
    $g.FillPath($br, $gp)
    $br.Dispose()
    $gp.Dispose()
    $sf.Dispose()
}

function Load-Map([int]$seq) {
    $item = $idx[$seq]
    $tmp = [System.Drawing.Image]::FromFile((Join-Path $srcDir $item.png))
    $bmp = New-Object System.Drawing.Bitmap($tmp.Width, $tmp.Height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.DrawImage($tmp, 0, 0, $tmp.Width, $tmp.Height)
    $g.Dispose(); $tmp.Dispose()
    return @($bmp, $item.hash)
}

function Save-Map([System.Drawing.Bitmap]$bmp, [string]$hash) {
    $bmp.Save((Join-Path $outDir ($hash + '.png')), [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

# 0. M0084 (128x128) - Gen-san's house shoji sliding door ("源" -> "겐")
# Unconditionally reconstruct 100% clean shoji lattice across left (x=4..59) & right (x=67..122) panes
# from the clean outer lattice columns (x=4..17 and x=109..122) so ZERO ghost strokes remain!
$bmp, $h = Load-Map 84
$srcCopy = New-Object System.Drawing.Bitmap($bmp)
for ($y = 4; $y -le 83; $y++) {
    for ($x = 4; $x -le 59; $x++) {
        $refX = 4 + (($x - 4) % 14)
        $bmp.SetPixel($x, $y, $srcCopy.GetPixel($refX, $y))
    }
    for ($x = 67; $x -le 122; $x++) {
        # Right door has 4 panes of width 14 starting at x=67 (67..80, 81..94, 95..108, 109..122)
        $refX = 109 + (($x - 67) % 14)
        $bmp.SetPixel($x, $y, $srcCopy.GetPixel($refX, $y))
    }
}
$srcCopy.Dispose()
# Draw authentic dark-ink brush circle + "겐" on a temporary overlay, then multiply/blend onto shoji (excluding center wooden stile x=60..66)
$inkLayer = New-Object System.Drawing.Bitmap(128, 128, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$ig = [System.Drawing.Graphics]::FromImage($inkLayer)
$ig.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$ig.Clear([System.Drawing.Color]::Transparent)
$inkPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 52, 52, 58), 8.5)
$ig.DrawEllipse($inkPen, 23, 9, 82, 71)
$inkPen.Dispose()
Draw-SignText $ig '겐' 26 11 76 66 52.0 ([System.Drawing.Color]::FromArgb(255, 52, 52, 58)) ([System.Drawing.Color]::Transparent) 0
$ig.Dispose()
# Composite inkLayer onto shoji with alpha 0.84, keeping center wooden frame (x=60..66) intact
for ($y = 4; $y -le 83; $y++) {
    for ($x = 4; $x -le 122; $x++) {
        if ($x -ge 60 -and $x -le 66) { continue }
        $ic = $inkLayer.GetPixel($x, $y)
        if ($ic.A -gt 10) {
            $bc = $bmp.GetPixel($x, $y)
            $a = ($ic.A / 255.0) * 0.84
            $r = [int]([math]::Round($bc.R * (1 - $a) + $ic.R * $a))
            $gr = [int]([math]::Round($bc.G * (1 - $a) + $ic.G * $a))
            $b = [int]([math]::Round($bc.B * (1 - $a) + $ic.B * $a))
            $bmp.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(255, $r, $gr, $b))
        }
    }
}
$inkLayer.Dispose()
Save-Map $bmp $h

# 1. M0001 (128x128) - Highway LED sign "交通規制中" (x=2..72, y=38..56)
$bmp, $h = Load-Map 1
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.FillRectangle([System.Drawing.Brushes]::Black, 1, 37, 80, 19)
Draw-SignText $g '교통 통제 중' 2 38 78 17 12.0 ([System.Drawing.Color]::FromArgb(255, 255, 165, 35)) ([System.Drawing.Color]::Transparent) 0
$g.Dispose(); Save-Map $bmp $h

# 2. M0105 (128x128) - Bathhouse "女", "男", "部乱目湯"
# Preserve 100% of the cloth top-to-bottom gradient and center noren slits via vertical interpolation from clean rows!
$bmp, $h = Load-Map 105
for ($x = 0; $x -le 81; $x++) {
    # Red "女" (x=0..40) & Blue "男" (x=41..81): interpolate y=5..36 from clean row 4 & row 37
    $cTop = $bmp.GetPixel($x, 4)
    $cBot = $bmp.GetPixel($x, 37)
    for ($y = 5; $y -le 36; $y++) {
        $t = ($y - 4) / 33.0
        $r = [int]([math]::Round($cTop.R * (1 - $t) + $cBot.R * $t))
        $gr = [int]([math]::Round($cTop.G * (1 - $t) + $cBot.G * $t))
        $b = [int]([math]::Round($cTop.B * (1 - $t) + $cBot.B * $t))
        $bmp.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(255, $r, $gr, $b))
    }
    # Green "部乱目湯" (x=0..81): interpolate y=45..70 from clean row 44 & row 71
    $cTop2 = $bmp.GetPixel($x, 44)
    $cBot2 = $bmp.GetPixel($x, 71)
    for ($y = 45; $y -le 70; $y++) {
        $t = ($y - 44) / 27.0
        $r = [int]([math]::Round($cTop2.R * (1 - $t) + $cBot2.R * $t))
        $gr = [int]([math]::Round($cTop2.G * (1 - $t) + $cBot2.G * $t))
        $b = [int]([math]::Round($cTop2.B * (1 - $t) + $cBot2.B * $t))
        $bmp.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(255, $r, $gr, $b))
    }
}
$g = [System.Drawing.Graphics]::FromImage($bmp)
Draw-SignText $g '여' 4 5 34 32 23.0 ([System.Drawing.Color]::FromArgb(255, 232, 228, 226)) ([System.Drawing.Color]::FromArgb(255, 16, 14, 16)) 3.2
Draw-SignText $g '남' 44 5 34 32 23.0 ([System.Drawing.Color]::FromArgb(255, 232, 228, 226)) ([System.Drawing.Color]::FromArgb(255, 16, 14, 16)) 3.2
Draw-SignText $g '베란메탕' 4 45 74 26 17.5 ([System.Drawing.Color]::FromArgb(255, 232, 228, 226)) ([System.Drawing.Color]::FromArgb(255, 16, 14, 16)) 3.0
$g.Dispose(); Save-Map $bmp $h

# 3. M0120 (64x128) - Stage 1 Doghouse "しろ / のいえ" (x=2..31, y=70..89)
$bmp, $h = Load-Map 120
$g = [System.Drawing.Graphics]::FromImage($bmp)
$woodBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 162, 152, 138))
$g.FillRectangle($woodBr, 2, 71, 29, 17)
Draw-SignText $g '시로의 집' 1 70 31 19 8.2 ([System.Drawing.Color]::FromArgb(255, 58, 22, 16)) ([System.Drawing.Color]::Transparent) 0
$woodBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 4. M0141 (256x256) - Ramen shop noren "中華そば" (x=130..235, y=83..111) & red lantern "ラーメン" (x=234..250, y=200..247)
$bmp, $h = Load-Map 141
# Clean noren interior (y=83..111, x=130..235) by copying clean fabric row y=83 vertically (preserves slits & shading!)
for ($y = 84; $y -le 110; $y++) {
    for ($x = 130; $x -le 235; $x++) {
        $bmp.SetPixel($x, $y, $bmp.GetPixel($x, 83))
    }
}
# Clean red lantern text strip (x=234..250, y=200..247) by copying clean ribbed lantern column x=217..233 horizontally!
for ($y = 200; $y -le 247; $y++) {
    for ($dx = 0; $dx -le 16; $dx++) {
        $bmp.SetPixel(234 + $dx, $y, $bmp.GetPixel(217 + $dx, $y))
    }
}
$g = [System.Drawing.Graphics]::FromImage($bmp)
# Draw each syllable centered in its exact noren flap (black fill + crisp white outline, matching original 中華そば!)
$flaps = @(
    @('중', 130, 26),
    @('화', 156, 26),
    @('소', 183, 26),
    @('바', 209, 26)
)
foreach ($fl in $flaps) {
    Draw-SignText $g $fl[0] $fl[1] 84 $fl[2] 26 20.5 ([System.Drawing.Color]::FromArgb(255, 22, 18, 18)) ([System.Drawing.Color]::FromArgb(255, 248, 244, 238)) 3.0
}
# Draw vertical "라 / 멘" on the red lantern (black fill + crisp white outline, matching original ラーメン!)
Draw-SignText $g '라' 234 203 17 20 15.0 ([System.Drawing.Color]::FromArgb(255, 22, 18, 18)) ([System.Drawing.Color]::FromArgb(255, 248, 244, 238)) 2.6
Draw-SignText $g '멘' 234 224 17 20 15.0 ([System.Drawing.Color]::FromArgb(255, 22, 18, 18)) ([System.Drawing.Color]::FromArgb(255, 248, 244, 238)) 2.6
$g.Dispose(); Save-Map $bmp $h

# 5. M0164 (128x128) - Blue construction sheet "クロモク建設(株)" (x=68..122, y=106..120)
$bmp, $h = Load-Map 164
$g = [System.Drawing.Graphics]::FromImage($bmp)
$clothBr = New-Object System.Drawing.SolidBrush($bmp.GetPixel(80, 90))
$g.FillRectangle($clothBr, 66, 105, 58, 16)
Draw-SignText $g '쿠로모쿠 건설' 66 105 58 16 9.0 ([System.Drawing.Color]::FromArgb(255, 175, 185, 200)) ([System.Drawing.Color]::Transparent) 0
$clothBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 6. M0216 (64x64) - "貸ボートあります" (x=1..63, y=2..30)
$bmp, $h = Load-Map 216
$g = [System.Drawing.Graphics]::FromImage($bmp)
$bgBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 212, 208, 198))
$g.FillRectangle($bgBr, 1, 2, 62, 28)
Draw-SignText $g '보트 대여' 1 2 62 16 12.5 ([System.Drawing.Color]::FromArgb(255, 165, 28, 28)) ([System.Drawing.Color]::Transparent) 0
Draw-SignText $g '있습니다' 1 16 62 14 10.5 ([System.Drawing.Color]::FromArgb(255, 32, 48, 88)) ([System.Drawing.Color]::Transparent) 0
$bgBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 7. M0233 (128x64) - Beach stall menu (生ビール 700円 / 酎ハイ 600円 / かき氷 400円)
$bmp, $h = Load-Map 233
$g = [System.Drawing.Graphics]::FromImage($bmp)
$mBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 232, 228, 220))
$g.FillRectangle($mBr, 2, 2, 60, 28)
Draw-SignText $g '생맥주' 2 2 44 16 12.0 ([System.Drawing.Color]::FromArgb(255, 130, 30, 25)) ([System.Drawing.Color]::Transparent) 0
Draw-SignText $g '700엔' 24 16 38 13 10.0 ([System.Drawing.Color]::FromArgb(255, 35, 30, 28)) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($mBr, 2, 34, 60, 28)
Draw-SignText $g '츄하이' 2 34 44 16 12.0 ([System.Drawing.Color]::FromArgb(255, 130, 30, 25)) ([System.Drawing.Color]::Transparent) 0
Draw-SignText $g '600엔' 24 48 38 13 10.0 ([System.Drawing.Color]::FromArgb(255, 35, 30, 28)) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($mBr, 66, 34, 60, 28)
Draw-SignText $g '빙수' 66 34 44 16 12.0 ([System.Drawing.Color]::FromArgb(255, 35, 70, 155)) ([System.Drawing.Color]::Transparent) 0
Draw-SignText $g '400엔' 88 48 38 13 10.0 ([System.Drawing.Color]::FromArgb(255, 35, 30, 28)) ([System.Drawing.Color]::Transparent) 0
$mBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 8. M0244 (64x64) - "民宿つきしろ"
$bmp, $h = Load-Map 244
$g = [System.Drawing.Graphics]::FromImage($bmp)
$wBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 186, 182, 178))
$g.FillRectangle($wBr, 2, 2, 60, 30)
Draw-SignText $g '민박' 2 2 28 13 9.5 ([System.Drawing.Color]::FromArgb(255, 45, 75, 118)) ([System.Drawing.Color]::Transparent) 0
Draw-SignText $g '츠키시로' 2 14 60 18 13.5 ([System.Drawing.Color]::FromArgb(255, 135, 38, 35)) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($wBr, 2, 36, 60, 16)
Draw-SignText $g '민박 츠키시로' 2 36 60 16 9.5 ([System.Drawing.Color]::FromArgb(255, 115, 35, 32)) ([System.Drawing.Color]::Transparent) 0
$wBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 9. M0269 (128x128) - TV station "Bスタジオ" (x=58..126, y=36..54 and x=54..122, y=58..82)
$bmp, $h = Load-Map 269
$g = [System.Drawing.Graphics]::FromImage($bmp)
$gBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 158, 160, 162))
$g.FillRectangle($gBr, 58, 37, 67, 17)
Draw-SignText $g 'B 스튜디오' 58 37 67 17 12.0 ([System.Drawing.Color]::FromArgb(255, 25, 25, 28)) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($gBr, 56, 60, 64, 20)
Draw-SignText $g 'B 스튜디오' 56 60 64 20 12.0 ([System.Drawing.Color]::FromArgb(255, 25, 25, 28)) ([System.Drawing.Color]::Transparent) 0
$gBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 10. M0282 (128x64) - TV show banner "あの人に会いたい / 感動の再会スペシャル" (y=2..38)
$bmp, $h = Load-Map 282
$g = [System.Drawing.Graphics]::FromImage($bmp)
$bBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 76, 86, 168))
$g.FillRectangle($bBr, 4, 4, 120, 32)
Draw-SignText $g '그 사람이 보고 싶어' 4 4 120 19 13.5 ([System.Drawing.Color]::FromArgb(255, 255, 210, 120)) ([System.Drawing.Color]::FromArgb(255, 180, 30, 50)) 1.8
Draw-SignText $g '감동의 재회 스페셜' 4 22 120 14 9.5 ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(255, 30, 35, 85)) 1.4
$bBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 11. M0477 (192x128) - Bloody wall graffiti "キケン" -> "위험" (desaturate only red graffiti pixels seamlessly!)
$bmp, $h = Load-Map 477
for ($y = 10; $y -lt 124; $y++) {
    for ($x = 8; $x -lt 115; $x++) {
        $c = $bmp.GetPixel($x, $y)
        if (($c.R - $c.G) -gt 14) {
            $gVal = [int]([math]::Min(255, ($c.G + $c.B) / 2 + 16))
            $bmp.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(255, $gVal, $gVal, $gVal))
        }
    }
}
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.TranslateTransform(54, 58)
$g.RotateTransform(42)
Draw-SignText $g '위험' -32 -16 64 32 24.0 ([System.Drawing.Color]::FromArgb(210, 175, 28, 28)) ([System.Drawing.Color]::Transparent) 0
$g.ResetTransform()
$g.Dispose(); Save-Map $bmp $h

# 12. M0495 (128x64) - Hospital directory
$bmp, $h = Load-Map 495
$g = [System.Drawing.Graphics]::FromImage($bmp)
$hBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 118, 114, 108))
$g.FillRectangle($hBr, 4, 4, 68, 14)
Draw-SignText $g '종합안내·접수' 4 4 68 14 9.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($hBr, 78, 4, 44, 14)
Draw-SignText $g '수 납' 78 4 44 14 10.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($hBr, 4, 24, 48, 14)
Draw-SignText $g '진료실 1' 4 24 48 14 9.5 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($hBr, 4, 44, 48, 14)
Draw-SignText $g '진료실 2' 4 44 48 14 9.5 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($hBr, 56, 24, 34, 14)
Draw-SignText $g '화장실' 56 24 34 14 9.5 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Transparent) 0
$hBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 13. M0557 (128x128) - Stadium scoreboard "ぶっ飛ばせ！ / サヨナラ！" (x=8..98, y=28..64)
$bmp, $h = Load-Map 557
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.FillRectangle([System.Drawing.Brushes]::Black, 8, 28, 90, 36)
Draw-SignText $g '날려 버려!' 8 29 90 17 13.0 ([System.Drawing.Color]::FromArgb(255, 255, 130, 35)) ([System.Drawing.Color]::Transparent) 0
Draw-SignText $g '끝내기!' 8 46 90 17 13.0 ([System.Drawing.Color]::FromArgb(255, 255, 130, 35)) ([System.Drawing.Color]::Transparent) 0
$g.Dispose(); Save-Map $bmp $h

# 14. M0561 (128x128) - Dugout sign "三塁側ベンチ" (x=54..125, y=88..108)
$bmp, $h = Load-Map 561
$g = [System.Drawing.Graphics]::FromImage($bmp)
$dBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 224, 224, 224))
$g.FillRectangle($dBr, 55, 90, 70, 17)
Draw-SignText $g '3루측 벤치' 55 90 70 17 12.0 ([System.Drawing.Color]::FromArgb(255, 28, 28, 32)) ([System.Drawing.Color]::Transparent) 0
$dBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 15. M0565 (64x32) - Stadium banner "源三"
$bmp, $h = Load-Map 565
$g = [System.Drawing.Graphics]::FromImage($bmp)
$b565 = New-Object System.Drawing.SolidBrush($bmp.GetPixel(2, 2))
$g.FillRectangle($b565, 2, 2, 50, 28)
Draw-SignText $g '겐조' 2 2 50 28 21.0 ([System.Drawing.Color]::FromArgb(255, 220, 72, 62)) ([System.Drawing.Color]::Black) 2.6
$b565.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 16. M0566 (64x32) - Stadium banner "黒木組"
$bmp, $h = Load-Map 566
$g = [System.Drawing.Graphics]::FromImage($bmp)
$b566 = New-Object System.Drawing.SolidBrush($bmp.GetPixel(2, 2))
$g.FillRectangle($b566, 2, 2, 50, 28)
Draw-SignText $g '쿠로모쿠파' 2 2 50 28 14.0 ([System.Drawing.Color]::FromArgb(255, 18, 18, 22)) ([System.Drawing.Color]::Transparent) 0
$b566.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 17. M0665 (128x64) - "ダイクマン ヒーローショー"
$bmp, $h = Load-Map 665
$g = [System.Drawing.Graphics]::FromImage($bmp)
$grad = New-Object System.Drawing.Drawing2D.LinearGradientBrush((New-Object System.Drawing.Point(0, 0)), (New-Object System.Drawing.Point(0, 44)), [System.Drawing.Color]::FromArgb(255, 245, 200, 20), [System.Drawing.Color]::FromArgb(255, 195, 50, 15))
$g.FillRectangle($grad, 0, 0, 128, 44)
$grad.Dispose()
Draw-SignText $g '다이쿠맨' 2 2 108 26 22.0 ([System.Drawing.Color]::FromArgb(255, 225, 38, 28)) ([System.Drawing.Color]::White) 3.0
Draw-SignText $g '히어로 쇼' 52 26 74 16 11.5 ([System.Drawing.Color]::FromArgb(255, 255, 245, 120)) ([System.Drawing.Color]::FromArgb(255, 140, 20, 10)) 2.0
$g.Dispose(); Save-Map $bmp $h

# 18. M0667 (64x64) - Daikuman poster bottom label "ダイクマン" (x=4..60, y=42..62)
$bmp, $h = Load-Map 667
$g = [System.Drawing.Graphics]::FromImage($bmp)
Draw-SignText $g '다이쿠맨' 3 43 58 19 14.5 ([System.Drawing.Color]::FromArgb(255, 225, 38, 28)) ([System.Drawing.Color]::White) 2.6
$g.Dispose(); Save-Map $bmp $h

# 19. M0676 (64x128) - Rakugo stage placard "てやん亭源三" (x=4..28, y=10..124)
$bmp, $h = Load-Map 676
$g = [System.Drawing.Graphics]::FromImage($bmp)
$pBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 225, 225, 225))
$g.FillRectangle($pBr, 4, 10, 22, 114)
Draw-SignText $g '테얀테이 겐조' 3 10 24 114 14.0 ([System.Drawing.Color]::FromArgb(255, 18, 18, 20)) ([System.Drawing.Color]::Transparent) 0 $true
$pBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 20. M0743 (128x32) - Kuromoku HQ plaque "黒木組 株式会社"
$bmp, $h = Load-Map 743
$g = [System.Drawing.Graphics]::FromImage($bmp)
$plqBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 88, 92, 96))
$g.FillRectangle($plqBr, 4, 5, 120, 22)
Draw-SignText $g '쿠로모쿠파 주식회사' 4 5 120 22 14.5 ([System.Drawing.Color]::FromArgb(255, 215, 220, 225)) ([System.Drawing.Color]::FromArgb(255, 25, 28, 30)) 2.0
$plqBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

# 21. M0746 (64x64) - Office door plaques "総務課" (y=32..47) & "給湯室" (y=48..63)
$bmp, $h = Load-Map 746
$g = [System.Drawing.Graphics]::FromImage($bmp)
$oBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 198, 198, 200))
$g.FillRectangle($oBr, 4, 34, 56, 12)
Draw-SignText $g '총무과' 4 33 56 14 10.5 ([System.Drawing.Color]::FromArgb(255, 28, 28, 32)) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($oBr, 4, 50, 56, 12)
Draw-SignText $g '탕비실' 4 49 56 14 10.5 ([System.Drawing.Color]::FromArgb(255, 28, 28, 32)) ([System.Drawing.Color]::Transparent) 0
$oBr.Dispose()
$g.Dispose(); Save-Map $bmp $h

Write-Output 'RENDER_MAP_GIMS_DONE: 21'
