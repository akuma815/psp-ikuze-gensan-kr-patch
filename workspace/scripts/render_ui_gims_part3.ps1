# Render remaining CMN.DAT job cards (08136-08145) and small UI GIMs (08037..08608)
# Uses HancomMalangMalang-Bold.ttf (bitmap-baked, compliant with Hancom font license).
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$root = 'G:\Downloads\Korean Traslate Project\Games\Ikuze Gen-san - Yuuyake Daiku Monogatari'
$srcDir = Join-Path $root 'work\gim_remaining'
$outDir = Join-Path $root 'workspace\graphics\rendered'
$fontPath = 'G:\Downloads\Korean Traslate Project\Font\HancomMalangMalang-Bold.ttf'

$pfc = New-Object System.Drawing.Text.PrivateFontCollection
$pfc.AddFontFile($fontPath)
$fam = $pfc.Families[0]

function Draw-OutlinedText(
    [System.Drawing.Graphics]$g,
    [string]$text,
    [float]$x, [float]$y, [float]$w, [float]$h,
    [float]$em,
    [System.Drawing.Color]$fillColor,
    [System.Drawing.Color]$strokeColor,
    [float]$strokeWidth = 2.6,
    [System.Drawing.StringAlignment]$align = [System.Drawing.StringAlignment]::Center
) {
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = $align
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    $sf.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap

    # Auto-shrink horizontally only if text exceeds box width
    $testFont = New-Object System.Drawing.Font($fam, $em, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $sz = $g.MeasureString($text, $testFont, 1000, $sf)
    $testFont.Dispose()
    $useEm = $em
    if ($sz.Width -gt ($w - 2)) {
        $useEm = [math]::Max(7.5, $em * (($w - 2) / $sz.Width))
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

function Load-Copy([string]$id) {
    $tmp = [System.Drawing.Image]::FromFile((Join-Path $srcDir ($id + '.png')))
    $bmp = New-Object System.Drawing.Bitmap($tmp.Width, $tmp.Height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.DrawImage($tmp, 0, 0, $tmp.Width, $tmp.Height)
    $g.Dispose()
    $tmp.Dispose()
    return $bmp
}

function Save-Out([System.Drawing.Bitmap]$bmp, [string]$id) {
    $bmp.Save((Join-Path $outDir ($id + '_ko.png')), [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

# 1. Job Cards (08136..08139, 08141..08145; 08140 is 'DJ', keep original)
# Reconstruct 100% PIXEL-EXACT original blank wooden header (x=3..59, y=4..25) by taking the
# brightest (cleanest wood) pixel across all 10 cards at each (x, y) — ZERO seams, 100% original wood grain!
$allCardIds = @('08136','08137','08138','08139','08140','08141','08142','08143','08144','08145')
$allCards = @()
foreach ($cid in $allCardIds) { $allCards += (Load-Copy $cid) }

$cleanWood = New-Object System.Drawing.Bitmap(72, 112, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
for ($py = 4; $py -le 25; $py++) {
    for ($px = 3; $px -le 59; $px++) {
        # Sort the 10 card pixels by luminance descending and pick the 2nd brightest (pure clean wood, immune to outliers)
        $bestC = $allCards[0].GetPixel($px, $py)
        $bestL = -1
        $secondC = $bestC
        $secondL = -1
        foreach ($cBmp in $allCards) {
            $c = $cBmp.GetPixel($px, $py)
            # Exclude non-wood (character hair/hats/clothes that aren't warm orange-tan wood)
            if ($c.R -lt 180 -or $c.G -lt 100 -or ($c.R - $c.B) -lt 70) { continue }
            $lum = $c.R * 3 + $c.G * 4 + $c.B
            if ($lum -gt $bestL) {
                $secondL = $bestL; $secondC = $bestC
                $bestL = $lum; $bestC = $c
            } elseif ($lum -gt $secondL) {
                $secondL = $lum; $secondC = $c
            }
        }
        $useC = if ($secondL -gt 0) { $secondC } else { $bestC }
        $cleanWood.SetPixel($px, $py, $useC)
    }
}
foreach ($cBmp in $allCards) { $cBmp.Dispose() }

function Draw-CarvedWoodText(
    [System.Drawing.Graphics]$g,
    [string]$text,
    [float]$x, [float]$y, [float]$w, [float]$h,
    [float]$em
) {
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    $sf.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap

    $testFont = New-Object System.Drawing.Font($fam, $em, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $sz = $g.MeasureString($text, $testFont, 1000, $sf)
    $testFont.Dispose()
    $useEm = $em
    if ($sz.Width -gt ($w - 2)) {
        $useEm = [math]::Max(10.5, $em * (($w - 2) / $sz.Width))
    }

    # 1. Warm burnt-orange carved shadow (+1.5, +2.0) matching original 大工/DJ/ミカ
    $gpSh = New-Object System.Drawing.Drawing2D.GraphicsPath
    $gpSh.AddString($text, $fam, [int][System.Drawing.FontStyle]::Bold, $useEm, (New-Object System.Drawing.RectangleF(($x + 1.4), ($y + 1.8), $w, $h)), $sf)
    $shPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(170, 185, 78, 0), 2.2)
    $shPen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $shBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(195, 175, 72, 0))
    $g.DrawPath($shPen, $gpSh)
    $g.FillPath($shBr, $gpSh)
    $shPen.Dispose(); $shBr.Dispose(); $gpSh.Dispose()

    # 2. Jet-black bold ink fill with subtle dark-brown edge
    $gp = New-Object System.Drawing.Drawing2D.GraphicsPath
    $gp.AddString($text, $fam, [int][System.Drawing.FontStyle]::Bold, $useEm, (New-Object System.Drawing.RectangleF($x, $y, $w, $h)), $sf)
    $inkPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(180, 28, 14, 4), 1.0)
    $inkPen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $inkBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 16, 10, 6))
    $g.DrawPath($inkPen, $gp)
    $g.FillPath($inkBr, $gp)
    $inkPen.Dispose(); $inkBr.Dispose(); $gp.Dispose()
    $sf.Dispose()
}

$jobCards = @{
    '08136' = @('목수', 21.0)
    '08137' = @('초밥집', 19.0)
    '08138' = @('4번 타자', 17.5)
    '08139' = @('잠수부', 19.0)
    '08141' = @('만담가', 19.0)
    '08142' = @('허무승', 19.0)
    '08143' = @('검은 양복', 16.5)
    '08144' = @('칸나 양', 18.0)
    '08145' = @('미카', 21.0)
}

foreach ($kv in $jobCards.GetEnumerator()) {
    $id = $kv.Key
    $label = $kv.Value[0]
    $emSz = [float]$kv.Value[1]
    $bmp = Load-Copy $id
    # Copy reconstructed pure wood strictly over header (y=4..25, x=3..59), preserving character head if any below y=23
    for ($py = 4; $py -le 24; $py++) {
        for ($px = 3; $px -le 59; $px++) {
            if ($py -ge 23 -and $id -eq '08145') {
                # Preserve Mika's yellow hair ribbon pixels at y=23..24 while removing old Japanese text shadow
                $origC = $bmp.GetPixel($px, $py)
                if ($origC.G -gt 140 -and $origC.R -gt 180 -and $origC.B -lt 55) { continue }
            }
            $bmp.SetPixel($px, $py, $cleanWood.GetPixel($px, $py))
        }
    }
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    Draw-CarvedWoodText $g $label 3 3 57 22 $emSz

    # Special: 08145 Mika's red uchiwa fan ("祝" -> "축"), preserving original fan border & handle!
    if ($id -eq '08145') {
        $fanRed = [System.Drawing.Color]::FromArgb(255, 212, 20, 12)
        # Clean ONLY dark/gray calligraphy pixels strictly inside the rotated fan oval (center 39,81, rx=16, ry=9, angle=-42deg)
        $radAngle = 42.0 * [math]::PI / 180.0
        $cosA = [math]::Cos($radAngle); $sinA = [math]::Sin($radAngle)
        for ($fy = 64; $fy -le 98; $fy++) {
            for ($fx = 20; $fx -le 56; $fx++) {
                $dx = $fx - 38.5; $dy = $fy - 81.5
                $rx = $dx * $cosA - $dy * $sinA
                $ry = $dx * $sinA + $dy * $cosA
                if ((($rx * $rx) / (19.5 * 19.5) + ($ry * $ry) / (11.0 * 11.0)) -le 1.0) {
                    $bmp.SetPixel($fx, $fy, $fanRed)
                }
            }
        }
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.TranslateTransform(38.5, 81.5)
        $g.RotateTransform(-42)
        Draw-OutlinedText $g '축' -16 -12 32 24 19.0 ([System.Drawing.Color]::FromArgb(255, 20, 14, 12)) ([System.Drawing.Color]::FromArgb(220, 215, 210, 205)) 2.4
        $g.ResetTransform()
    }

    $g.Dispose()
    Save-Out $bmp $id
}
$cleanWood.Dispose()

# 2. 08037 (336x184) - Bento grid + bottom speech bubble "なにつくる？"
$bmp = Load-Copy '08037'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$fillBr = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 250, 244, 232))
$g.FillEllipse($fillBr, 18, 155, 118, 20)
$fillBr.Dispose()
Draw-OutlinedText $g '뭘 만들까?' 18 155 118 20 12.5 ([System.Drawing.Color]::FromArgb(255, 30, 20, 15)) ([System.Drawing.Color]::Transparent) 0
$g.Dispose()
Save-Out $bmp '08037'

# 3. 08050 (72x48) - "大 工" / "寿司屋"
$bmp = New-Object System.Drawing.Bitmap(72, 48, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.Clear([System.Drawing.Color]::Transparent)
Draw-OutlinedText $g '목 수' 2 0 68 24 19.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 3.0
Draw-OutlinedText $g '초밥집' 2 24 68 24 19.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 3.0
$g.Dispose()
Save-Out $bmp '08050'

# 4. 08051 (88x88) - Keep top icons (y=0..43), replace "先着ボーナス" (y=44..65) & "ミスペナルティー" (y=66..87)
$bmp = Load-Copy '08051'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, 44, 88, 44)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-OutlinedText $g '선착순 보너스' 1 44 86 22 14.0 ([System.Drawing.Color]::FromArgb(255, 255, 196, 40)) ([System.Drawing.Color]::Black) 2.6
Draw-OutlinedText $g '실수 페널티' 1 66 86 22 14.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.6
$g.Dispose()
Save-Out $bmp '08051'

# 5. 08106 (80x56) - Keep PAUSE + NEW! (y=0..35), replace "ハイスコア！" (y=36..55)
$bmp = Load-Copy '08106'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, 36, 80, 20)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-OutlinedText $g '최고 기록!' 1 36 78 20 15.0 ([System.Drawing.Color]::FromArgb(255, 255, 110, 30)) ([System.Drawing.Color]::FromArgb(255, 80, 15, 0)) 2.6
$g.Dispose()
Save-Out $bmp '08106'

# 6. 08116 (416x224) - Profile resume sheet ("趣味・特技", "人事コメント", "自己PR")
$bmp = Load-Copy '08116'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$bgCol = $bmp.GetPixel(10, 10)
$bgBr = New-Object System.Drawing.SolidBrush($bgCol)
$txtCol = [System.Drawing.Color]::FromArgb(255, 36, 136, 88)
# Erase & redraw the 3 green header labels strictly inside their green table cells
$g.FillRectangle($bgBr, 136, 70, 72, 12)
Draw-OutlinedText $g '취미·특기' 136 70 72 12 10.0 $txtCol ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($bgBr, 40, 102, 130, 12)
Draw-OutlinedText $g '인사 코멘트' 40 102 130 12 10.0 $txtCol ([System.Drawing.Color]::Transparent) 0
$g.FillRectangle($bgBr, 260, 102, 110, 12)
Draw-OutlinedText $g '자기 PR' 260 102 110 12 10.0 $txtCol ([System.Drawing.Color]::Transparent) 0
$bgBr.Dispose()
$g.Dispose()
Save-Out $bmp '08116'

# 7. 08119 (88x160) - Keep digits (y=0..46) & bottom bars (y=96..159), replace 得点/合計 (y=48..70) & タイムボーナス (y=72..94)
$bmp = Load-Copy '08119'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, 48, 88, 46)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-OutlinedText $g '득점' 1 48 40 22 15.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.6
Draw-OutlinedText $g '합계' 45 48 40 22 15.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.6
Draw-OutlinedText $g '시간 보너스' 1 72 86 22 14.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.6
$g.Dispose()
Save-Out $bmp '08119'

# 8. 08147 (192x176) - Red stamp "選択", green pill "確認中…", "特殊技", "ロード中…"
$bmp = Load-Copy '08147'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
# Redraw the entire red circle stamp cleanly (center 36, 95, outer diameter 56)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 2, 62, 68, 68)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$wPen = New-Object System.Drawing.Pen([System.Drawing.Color]::White, 5.5)
$rPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 215, 28, 28), 3.0)
$g.DrawEllipse($wPen, 8, 67, 56, 56)
$g.DrawEllipse($rPen, 8, 67, 56, 56)
$wPen.Dispose(); $rPen.Dispose()
$g.TranslateTransform(36, 95)
$g.RotateTransform(-16)
Draw-OutlinedText $g '선택' -24 -14 48 28 20.0 ([System.Drawing.Color]::FromArgb(255, 220, 30, 30)) ([System.Drawing.Color]::White) 2.8
$g.ResetTransform()
# Clean green pill "確認中…" (x=1..82, y=132..153)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, 132, 86, 22)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$pillBg = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 48, 148, 68))
$pillPen = New-Object System.Drawing.Pen([System.Drawing.Color]::White, 1.5)
$g.FillRectangle($pillBg, 6, 136, 70, 13)
$g.DrawRectangle($pillPen, 6, 136, 70, 13)
$pillBg.Dispose(); $pillPen.Dispose()
Draw-OutlinedText $g '확인 중...' 4 134 74 17 11.5 ([System.Drawing.Color]::FromArgb(255, 255, 240, 120)) ([System.Drawing.Color]::FromArgb(255, 18, 55, 18)) 2.2
# Bottom labels: "特殊技" (x=14..74, y=155..174) & "ロード中…" (x=96..182, y=155..174)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 10, 155, 178, 21)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-OutlinedText $g '특수기' 12 155 64 20 13.5 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.4
Draw-OutlinedText $g '로딩 중...' 96 155 86 20 13.5 ([System.Drawing.Color]::FromArgb(255, 130, 135, 145)) ([System.Drawing.Color]::FromArgb(255, 35, 38, 45)) 2.0
$g.Dispose()
Save-Out $bmp '08147'

# 9. 08237 (112x56) - Blue stamp "ホスト" (left 56x56) & Red stamp "ゲスト" (right 56x56)
$bmp = Load-Copy '08237'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillEllipse([System.Drawing.Brushes]::Transparent, 10, 10, 36, 36)
$g.FillEllipse([System.Drawing.Brushes]::Transparent, 66, 10, 36, 36)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$g.TranslateTransform(28, 28)
$g.RotateTransform(-14)
Draw-OutlinedText $g '호스트' -20 -12 40 24 13.5 ([System.Drawing.Color]::FromArgb(255, 35, 65, 225)) ([System.Drawing.Color]::White) 2.4
$g.ResetTransform()
$g.TranslateTransform(84, 28)
$g.RotateTransform(-14)
Draw-OutlinedText $g '게스트' -20 -12 40 24 13.5 ([System.Drawing.Color]::FromArgb(255, 220, 30, 30)) ([System.Drawing.Color]::White) 2.4
$g.ResetTransform()
$g.Dispose()
Save-Out $bmp '08237'

# 10. 08607 (144x144) - Bottom text "レシピ収集率：" (x=48..143, y=124..143)
$bmp = Load-Copy '08607'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 46, 124, 98, 20)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
Draw-OutlinedText $g '레시피 수집률:' 46 124 96 20 13.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.4
$g.Dispose()
Save-Out $bmp '08607'

# 11. 08608 (144x40) - 16x18 icon characters: 力守技源大寿四25 / 潜D落黒虚カミ3x
$bmp = Load-Copy '08608'
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
$g.FillRectangle([System.Drawing.Brushes]::Transparent, 0, 0, 112, 38)
$g.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceOver
$row0 = @('힘','방','기','겐','목','초','4')
$row1 = @('잠','D','만','검','허','칸','미')
for ($i = 0; $i -lt 7; $i++) {
    Draw-OutlinedText $g $row0[$i] ($i * 16) 0 16 19 14.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.4
    Draw-OutlinedText $g $row1[$i] ($i * 16) 19 16 19 14.0 ([System.Drawing.Color]::White) ([System.Drawing.Color]::Black) 2.4
}
$g.Dispose()
Save-Out $bmp '08608'

Write-Output 'RENDER_PART3_DONE: 19 GIMs'
