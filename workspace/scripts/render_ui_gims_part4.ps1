# Render 23 additional CMN.DAT Kanji/Japanese graphics found in full audit:
# 00565, 00566, 00568, 00623, 00662, 00664, 00665, 00678, 00952, 01511, 02549, 02573,
# 08102, 08291, 08293, 08294, 08295, 08296, 08299, 08605, 08753, 09061, 09109, 09116 (24 total)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$root = 'G:\Downloads\Korean Traslate Project\Games\Ikuze Gen-san - Yuuyake Daiku Monogatari'
$srcDir = Join-Path $root 'work\cmn_audit'
$outDir = Join-Path $root 'workspace\graphics\rendered'
$pfc = New-Object System.Drawing.Text.PrivateFontCollection
$pfc.AddFontFile('G:\Downloads\Korean Traslate Project\Font\HancomMalangMalang-Bold.ttf')
$fam = $pfc.Families[0]

function Draw-Text(
    [System.Drawing.Graphics]$g,
    [string]$text,
    [float]$x, [float]$y, [float]$w, [float]$h,
    [float]$em,
    [System.Drawing.Color]$fillColor,
    [System.Drawing.Color]$strokeColor,
    [float]$strokeWidth = 2.4,
    [System.Drawing.StringAlignment]$align = [System.Drawing.StringAlignment]::Center
) {
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = $align
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    $sf.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap

    $tf = New-Object System.Drawing.Font($fam, $em, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $sz = $g.MeasureString($text, $tf, 1000, $sf)
    $tf.Dispose()
    $useEm = $em
    if ($sz.Width -gt ($w - 1)) { $useEm = [math]::Max(7.0, $em * (($w - 1) / $sz.Width)) }

    $gp = New-Object System.Drawing.Drawing2D.GraphicsPath
    $gp.AddString($text, $fam, [int][System.Drawing.FontStyle]::Bold, $useEm, (New-Object System.Drawing.RectangleF($x, $y, $w, $h)), $sf)
    if ($strokeWidth -gt 0) {
        $pen = New-Object System.Drawing.Pen($strokeColor, $strokeWidth)
        $pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
        $g.DrawPath($pen, $gp)
        $pen.Dispose()
    }
    $br = New-Object System.Drawing.SolidBrush($fillColor)
    $g.FillPath($br, $gp)
    $br.Dispose(); $gp.Dispose(); $sf.Dispose()
}

function Load-Aud([string]$id) {
    $tmp = [System.Drawing.Image]::FromFile((Join-Path $srcDir ($id + '.png')))
    $bmp = New-Object System.Drawing.Bitmap($tmp.Width, $tmp.Height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.DrawImage($tmp, 0, 0, $tmp.Width, $tmp.Height)
    $g.Dispose(); $tmp.Dispose()
    return $bmp
}

function Save-Aud([System.Drawing.Bitmap]$bmp, [string]$id) {
    $bmp.Save((Join-Path $outDir ($id + '_ko.png')), [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

# 1. Power-up pickup icons: 00565 (力->힘), 00566 (守->방), 00568 (技->기)
$pickups = @{
    '00565' = @('힘', [System.Drawing.Color]::FromArgb(255, 220, 32, 32), [System.Drawing.Color]::White)
    '00566' = @('방', [System.Drawing.Color]::FromArgb(255, 28, 175, 65), [System.Drawing.Color]::White)
    '00568' = @('기', [System.Drawing.Color]::FromArgb(255, 245, 210, 20), [System.Drawing.Color]::FromArgb(255, 110, 70, 0))
}
foreach ($kv in $pickups.GetEnumerator()) {
    $src = Load-Aud $kv.Key
    $w = $src.Width; $h = $src.Height; $src.Dispose()
    $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::Transparent)
    Draw-Text $g $kv.Value[0] 2 2 ($w - 4) ($h - 4) ([float]($h * 0.72)) $kv.Value[1] $kv.Value[2] 4.5
    $g.Dispose(); Save-Aud $bmp $kv.Key
}

# 2. 00623 (まぐろ -> 참치)
$bmp = Load-Aud '00623'
$w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
# Bottom right text area (~x=w*0.38..w-2, y=h*0.72..h-2)
$bgBr = New-Object System.Drawing.SolidBrush($bmp.GetPixel([int]($w * 0.2), [int]($h * 0.85)))
$g.FillRectangle($bgBr, [int]($w * 0.38), [int]($h * 0.75), [int]($w * 0.58), [int]($h * 0.23))
Draw-Text $g '참치' ([float]($w * 0.38)) ([float]($h * 0.74)) ([float]($w * 0.58)) ([float]($h * 0.24)) ([float]($h * 0.18)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(255, 20, 20, 50)) 2.4
$bgBr.Dispose(); $g.Dispose(); Save-Aud $bmp '00623'

# 3. 00662 (もぐもぐ / はらへった〜 / ごちそうさま〜) - keep top icons (y=0..h/2), replace bottom text half
$bmp = Load-Aud '00662'
$w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, [int]($h * 0.48), $w, $h - [int]($h * 0.48))
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-Text $g '냠냠' ([float]($w * 0.45)) ([float]($h * 0.49)) ([float]($w * 0.54)) ([float]($h * 0.16)) ([float]($h * 0.12)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.2
Draw-Text $g '배고파~' 2 ([float]($h * 0.65)) ($w - 4) ([float]($h * 0.16)) ([float]($h * 0.12)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.2
Draw-Text $g '잘 먹었어~' 2 ([float]($h * 0.81)) ($w - 4) ([float]($h * 0.17)) ([float]($h * 0.12)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.2
$g.Dispose(); Save-Aud $bmp '00662'

# 4. 00664 (プンプン -> 씩씩) - keep angry red face on top, replace bottom text band
$bmp = Load-Aud '00664'
$w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, [int]($h * 0.72), [int]($w * 0.82), $h - [int]($h * 0.72))
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-Text $g '씩씩' 2 ([float]($h * 0.72)) ([float]($w * 0.8)) ([float]($h * 0.26)) ([float]($h * 0.2)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.4
$g.Dispose(); Save-Aud $bmp '00664'

# 5. 00665 (まだ足りないよ〜 / もうちょっと〜)
$src = Load-Aud '00665'; $w = $src.Width; $h = $src.Height; $src.Dispose()
$bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp); $g.Clear([System.Drawing.Color]::Transparent)
Draw-Text $g '아직 모자라~' 2 2 ($w - 4) ([float]($h * 0.26)) ([float]($h * 0.17)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.4
Draw-Text $g '조금만 더~' 2 ([float]($h * 0.28)) ($w - 4) ([float]($h * 0.26)) ([float]($h * 0.17)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.4
$g.Dispose(); Save-Aud $bmp '00665'

# 6. 00678 (家があればなぁ / 家が建つかも？ / 家が建ったぞぉ！)
$src = Load-Aud '00678'; $w = $src.Width; $h = $src.Height; $src.Dispose()
$bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp); $g.Clear([System.Drawing.Color]::Transparent)
Draw-Text $g '집이 있었으면...' 2 2 ($w - 4) ([float]($h * 0.22)) ([float]($h * 0.15)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.2
Draw-Text $g '집이 지어질까?' 2 ([float]($h * 0.24)) ($w - 4) ([float]($h * 0.22)) ([float]($h * 0.15)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.2
Draw-Text $g '집이 완성됐다!' 2 ([float]($h * 0.46)) ($w - 4) ([float]($h * 0.22)) ([float]($h * 0.15)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.2
$g.Dispose(); Save-Aud $bmp '00678'

# 7. 00952 (破 -> 파) - keep bottom purple ring, replace top kanji
$bmp = Load-Aud '00952'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, 0, $w, [int]($h * 0.56))
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-Text $g '파' 2 2 ([float]($w * 0.62)) ([float]($h * 0.54)) ([float]($h * 0.44)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(255, 180, 40, 200)) 3.2
$g.Dispose(); Save-Aud $bmp '00952'

# 8. 01511 (Mika's 3D red uchiwa fan: 祝 -> 축)
# Reconstruct smooth radial crimson fan shading (ZERO flat rectangle!) and match original thick off-white outline + dark-brown ink
$bmp = Load-Aud '01511'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$gpFan = New-Object System.Drawing.Drawing2D.GraphicsPath
$gpFan.AddEllipse([float]($w * 0.14), [float]($h * 0.08), [float]($w * 0.72), [float]($h * 0.62))
$pgb = New-Object System.Drawing.Drawing2D.PathGradientBrush($gpFan)
$pgb.CenterColor = [System.Drawing.Color]::FromArgb(255, 196, 36, 22)
$pgb.SurroundColors = @([System.Drawing.Color]::FromArgb(255, 148, 22, 14))
$g.FillPath($pgb, $gpFan)
$pgb.Dispose(); $gpFan.Dispose()
Draw-Text $g '축' ([float]($w * 0.14)) ([float]($h * 0.08)) ([float]($w * 0.72)) ([float]($h * 0.60)) ([float]($h * 0.54)) ([System.Drawing.Color]::FromArgb(255, 46, 22, 14)) ([System.Drawing.Color]::FromArgb(255, 208, 202, 198)) 5.2
$g.Dispose(); Save-Aud $bmp '01511'

# 9. 02549 (氷 -> 빙수)
$bmp = Load-Aud '02549'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$wBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 242, 244, 246))
$g.FillRectangle($wBr, [int]($w * 0.18), [int]($h * 0.45), [int]($w * 0.64), [int]($h * 0.44))
Draw-Text $g '빙수' ([float]($w * 0.16)) ([float]($h * 0.45)) ([float]($w * 0.68)) ([float]($h * 0.44)) ([float]($h * 0.24)) ([System.Drawing.Color]::FromArgb(255, 195, 28, 32)) ([System.Drawing.Color]::Transparent) 0
$wBr.Dispose(); $g.Dispose(); Save-Aud $bmp '02549'

# 10. 02573 (海の家 西屋 / 歓迎 いらっしゃいませ / 生ビールあります)
$bmp = Load-Aud '02573'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$cBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 232, 228, 222))
$g.FillRectangle($cBr, 2, 2, [int]($w * 0.48), [int]($h * 0.46))
Draw-Text $g '바다의 집' 2 2 ([float]($w * 0.48)) ([float]($h * 0.17)) ([float]($h * 0.11)) ([System.Drawing.Color]::FromArgb(255, 30, 50, 110)) ([System.Drawing.Color]::Transparent) 0
Draw-Text $g '니시야' 2 ([float]($h * 0.18)) ([float]($w * 0.48)) ([float]($h * 0.28)) ([float]($h * 0.2)) ([System.Drawing.Color]::FromArgb(255, 175, 28, 28)) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($cBr, [int]($w * 0.52), 2, [int]($w * 0.46), [int]($h * 0.46))
Draw-Text $g '환 영' ([float]($w * 0.52)) 4 ([float]($w * 0.46)) ([float]($h * 0.22)) ([float]($h * 0.16)) ([System.Drawing.Color]::FromArgb(255, 40, 35, 32)) ([System.Drawing.Color]::Transparent) 0
Draw-Text $g '어서 오세요' ([float]($w * 0.52)) ([float]($h * 0.26)) ([float]($w * 0.46)) ([float]($h * 0.2)) ([float]($h * 0.11)) ([System.Drawing.Color]::FromArgb(255, 40, 35, 32)) ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($cBr, 2, [int]($h * 0.52), [int]($w * 0.48), [int]($h * 0.44))
Draw-Text $g '생맥주' 2 ([float]($h * 0.53)) ([float]($w * 0.48)) ([float]($h * 0.24)) ([float]($h * 0.17)) ([System.Drawing.Color]::FromArgb(255, 165, 30, 28)) ([System.Drawing.Color]::Transparent) 0
Draw-Text $g '있습니다' 2 ([float]($h * 0.76)) ([float]($w * 0.48)) ([float]($h * 0.18)) ([float]($h * 0.11)) ([System.Drawing.Color]::FromArgb(255, 35, 35, 35)) ([System.Drawing.Color]::Transparent) 0
$cBr.Dispose(); $g.Dispose(); Save-Aud $bmp '02573'

# 11. 08102 (Red stamp 済 -> 완료 in bottom-right corner, completely redrawn cleanly!)
$bmp = Load-Aud '08102'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, [int]($w * 0.48), [int]($h * 0.48), $w - [int]($w * 0.48), $h - [int]($h * 0.48))
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$sPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 215, 22, 22), 2.8)
$g.DrawEllipse($sPen, [float]($w * 0.52), [float]($h * 0.52), [float]($w * 0.44), [float]($h * 0.44))
$sPen.Dispose()
Draw-Text $g '완료' ([float]($w * 0.53)) ([float]($h * 0.53)) ([float]($w * 0.42)) ([float]($h * 0.42)) ([float]($w * 0.18)) ([System.Drawing.Color]::FromArgb(255, 215, 22, 22)) ([System.Drawing.Color]::Transparent) 0
$g.Dispose(); Save-Aud $bmp '08102'

# 12. 08291 (bottom-left tiny labels 秘伝 / ロード中…)
$bmp = Load-Aud '08291'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, [int]($h * 0.72), $w, $h - [int]($h * 0.72))
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-Text $g '비전' 1 ([float]($h * 0.73)) ([float]($w * 0.24)) ([float]($h * 0.14)) ([float]($h * 0.1)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 1.6
Draw-Text $g '로딩 중...' ([float]($w * 0.34)) ([float]($h * 0.85)) ([float]($w * 0.64)) ([float]($h * 0.14)) ([float]($h * 0.1)) ([System.Drawing.Color]::FromArgb(255, 130, 135, 145)) ([System.Drawing.Color]::FromArgb(255, 35, 38, 45)) 1.6
$g.Dispose(); Save-Aud $bmp '08291'

# 13. Large white circular seal icons: 08293 (職->직), 08294 (点->점), 08295 (時->시), 08296 (撃->격), 08299 (源->겐), 08605 (愛->애)
$seals = @{
    '08293' = '직'
    '08294' = '점'
    '08295' = '시'
    '08296' = '격'
    '08299' = '겐'
    '08605' = '애'
}
foreach ($kv in $seals.GetEnumerator()) {
    $src = Load-Aud $kv.Key; $w = $src.Width; $h = $src.Height; $src.Dispose()
    $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::Transparent)
    $pad = [float]($w * 0.06)
    $pen = New-Object System.Drawing.Pen([System.Drawing.Color]::White, [float]($w * 0.08))
    $g.DrawEllipse($pen, $pad, $pad, ($w - $pad * 2), ($h - $pad * 2))
    $pen.Dispose()
    Draw-Text $g $kv.Value ([float]($w * 0.12)) ([float]($h * 0.12)) ([float]($w * 0.76)) ([float]($h * 0.76)) ([float]($h * 0.56)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Transparent) 0
    $g.Dispose(); Save-Aud $bmp $kv.Key
}

# 14. 08753 (bottom-left red stamp 済 -> 완료, completely redrawn with exact circle bounds!)
$bmp = Load-Aud '08753'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, [int]($h * 0.64), [int]($w * 0.44), $h - [int]($h * 0.64))
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$sx = [float]($w * 0.04); $sy = [float]($h * 0.68); $sd = [float]($w * 0.36)
$wPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(200, 255, 255, 255), 4.6)
$rPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 212, 22, 22), 2.8)
$g.DrawEllipse($wPen, $sx, $sy, $sd, $sd)
$g.DrawEllipse($rPen, $sx, $sy, $sd, $sd)
$wPen.Dispose(); $rPen.Dispose()
Draw-Text $g '완료' ($sx + 2) ($sy + 2) ($sd - 4) ($sd - 4) ([float]($sd * 0.42)) ([System.Drawing.Color]::FromArgb(255, 212, 22, 22)) ([System.Drawing.Color]::FromArgb(190, 255, 255, 255)) 1.8
$g.Dispose(); Save-Aud $bmp '08753'

# 15. 09061 (夢をかえせ〜 -> 꿈을 돌려줘~)
$src = Load-Aud '09061'; $w = $src.Width; $h = $src.Height; $src.Dispose()
$bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp); $g.Clear([System.Drawing.Color]::Transparent)
Draw-Text $g '꿈을 돌려줘~' 2 2 ($w - 4) ([float]($h * 0.34)) ([float]($h * 0.24)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::FromArgb(255, 45, 25, 65)) 2.4
$g.Dispose(); Save-Aud $bmp '09061'

# 16. 09109 (は -> 하, right half of texture)
$bmp = Load-Aud '09109'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, [int]($w * 0.5), 0, $w - [int]($w * 0.5), [int]($h * 0.56))
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-Text $g '하' ([float]($w * 0.5)) 2 ([float]($w * 0.48)) ([float]($h * 0.52)) ([float]($h * 0.38)) ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.6
$g.Dispose(); Save-Aud $bmp '09109'

# 17. 09116 (Komuso sutra chant attack 6 phrases!)
$src = Load-Aud '09116'; $w = $src.Width; $h = $src.Height; $src.Dispose()
$bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp); $g.Clear([System.Drawing.Color]::Transparent)
$sutras = @('색즉시공','불고기정식','인과응보','아비규환','일확천금','의미불명')
$rowH = $h / 6.0
for ($i = 0; $i -lt 6; $i++) {
    Draw-Text $g $sutras[$i] 2 ([float]($i * $rowH)) ($w - 4) ([float]$rowH) ([float]($rowH * 0.72)) ([System.Drawing.Color]::FromArgb(255, 255, 220, 95)) ([System.Drawing.Color]::FromArgb(255, 165, 25, 195)) 2.4
}
$g.Dispose(); Save-Aud $bmp '09116'

# 18. 08041 (Control config silver pill "ボタン" -> "버튼")
$bmp = Load-Aud '08041'; $w = $bmp.Width; $h = $bmp.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
# Fill inner light-gray area of silver pill (x=w*0.53..w*0.66, y=h*0.44..h*0.58) cleanly
$pillCol = $bmp.GetPixel([int]($w * 0.48), [int]($h * 0.50))
$pBr = New-Object System.Drawing.SolidBrush($pillCol)
$g.FillRectangle($pBr, [int]($w * 0.535), [int]($h * 0.43), [int]($w * 0.125), [int]($h * 0.145))
$pBr.Dispose()
Draw-Text $g '버튼' ([float]($w * 0.535)) ([float]($h * 0.425)) ([float]($w * 0.125)) ([float]($h * 0.155)) 13.5 ([System.Drawing.Color]::FromArgb(255, 18, 18, 22)) ([System.Drawing.Color]::Transparent) 0
$g.Dispose(); Save-Aud $bmp '08041'

Write-Output 'RENDER_PART4_DONE: 25 GIMs'
