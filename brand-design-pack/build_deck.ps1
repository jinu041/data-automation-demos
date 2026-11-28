# Wholesale pitch deck for the fictional Tindervale Pepper Co.: 7 slides at 16:9, built with PowerPoint (COM) from native
# text boxes, shapes, freeforms and a table, then saved as PPTX and PDF with a 1920 x 1080 PNG of each slide.
# Run: pwsh -NoProfile -File build_deck.ps1   (Windows with PowerPoint; at the end it runs "python build.py deck")
# Safety: it will not start while PowerPoint is open (COM would attach to that window), it opens nothing in a window,
# and it quits only the PowerPoint it started, and only if nothing else was opened in it meanwhile.
$ErrorActionPreference = 'Stop'
if (Get-Process POWERPNT -ErrorAction SilentlyContinue) { throw 'PowerPoint is already running. Close it first; this script will not attach to it.' }
$out = Join-Path $PSScriptRoot 'deck'
New-Item -ItemType Directory -Force $out | Out-Null

$SERIF = 'Georgia'; $SANS = 'Segoe UI'; $SEMI = 'Segoe UI Semibold'
$INK = '2B1D16'; $CREAM = 'F6ECDA'; $PAPER = 'FFFAF2'; $CHILI = 'BF3620'; $MANGO = 'EF9A30'; $LEAF = '55803F'; $SMOKE = '7A3924'
$MUTED = '7E6E62'; $BODY = '4F4037'; $SAND = 'EFE1C8'
$uid = 0
$SAUCES = @(
    @{ No = 1; Name = 'Green Tomatillo'; Level = 'MILD'; Heat = 2; Color = $LEAF; Glass = '6F9B3D'; Notes = 'Tomatillo, jalapeño and lime'; Try = 'eggs, tacos, grain bowls' },
    @{ No = 2; Name = 'Smoky Chipotle'; Level = 'MEDIUM'; Heat = 3; Color = $SMOKE; Glass = '93401F'; Notes = 'Chipotle, roasted garlic, cider vinegar'; Try = 'burgers, beans, roast veg' },
    @{ No = 3; Name = 'Mango Habanero'; Level = 'HOT'; Heat = 4; Color = $MANGO; Glass = 'E98A2B'; Notes = 'Ripe mango, habanero and lime'; Try = 'chicken, fish, grilled pineapple' }
)

function C([string]$hex) {  # PowerPoint wants BGR
    [Convert]::ToInt32($hex.Substring(0, 2), 16) + 256 * [Convert]::ToInt32($hex.Substring(2, 2), 16) + 65536 * [Convert]::ToInt32($hex.Substring(4, 2), 16)
}
function Box($s, [double]$l, [double]$t, [double]$w, [double]$h, [string]$fill, [int]$type = 1, [double]$transp = 0, [double]$round = 0) {
    $sh = $s.Shapes.AddShape($type, $l, $t, $w, $h)
    $sh.Fill.Solid(); $sh.Fill.ForeColor.RGB = (C $fill); $sh.Fill.Transparency = $transp
    $sh.Line.Visible = 0; $sh.Shadow.Visible = 0
    if ($type -eq 5) { $sh.Adjustments.Item(1) = $(if ($round) { $round } else { [math]::Min(0.5, 10 / [math]::Min($w, $h)) }) }
    return $sh
}
function Txt($s, [double]$l, [double]$t, [double]$w, [double]$h, [string]$text, [double]$size, [string]$color,
    [string]$font = $SANS, [switch]$Bold, [switch]$Italic, [int]$Align = 1, [double]$Spacing = 0, [double]$Line = 1.1) {
    $tb = $s.Shapes.AddTextbox(1, $l, $t, $w, $h)
    $tf = $tb.TextFrame
    $tf.WordWrap = -1; $tf.AutoSize = 0
    $tf.MarginLeft = 0; $tf.MarginRight = 0; $tf.MarginTop = 0; $tf.MarginBottom = 0
    $tf.TextRange.Text = $text
    $r = $tf.TextRange
    $r.Font.Name = $font; $r.Font.Size = $size; $r.Font.Color.RGB = (C $color)
    $r.Font.Bold = $(if ($Bold) { -1 } else { 0 }); $r.Font.Italic = $(if ($Italic) { -1 } else { 0 })
    $r.ParagraphFormat.Alignment = $Align; $r.ParagraphFormat.SpaceWithin = $Line
    $r.LanguageID = 1033
    if ($Spacing) { $tb.TextFrame2.TextRange.Font.Spacing = $Spacing }
    return $tb
}
function Path($s, [double]$ox, [double]$oy, [double]$k, $cmds, [string]$fill, [string]$line = '', [double]$weight = 0) {
    # cmds: ('M', x, y) first, then ('L', x, y) or ('C', x1, y1, x2, y2, x, y), in units scaled by k from (ox, oy)
    $ff = $s.Shapes.BuildFreeform(1, $ox + $k * $cmds[0][1], $oy + $k * $cmds[0][2])
    foreach ($c in $cmds[1..($cmds.Count - 1)]) {
        if ($c[0] -eq 'L') { $ff.AddNodes(0, 0, $ox + $k * $c[1], $oy + $k * $c[2]) }
        else { $ff.AddNodes(1, 1, $ox + $k * $c[1], $oy + $k * $c[2], $ox + $k * $c[3], $oy + $k * $c[4], $ox + $k * $c[5], $oy + $k * $c[6]) }
    }
    $sh = $ff.ConvertToShape()
    if ($fill) { $sh.Fill.Solid(); $sh.Fill.ForeColor.RGB = (C $fill) } else { $sh.Fill.Visible = 0 }
    if ($line) { $sh.Line.Visible = -1; $sh.Line.ForeColor.RGB = (C $line); $sh.Line.Weight = $weight } else { $sh.Line.Visible = 0 }
    $sh.Shadow.Visible = 0
    return $sh
}
function GroupShapes($s, $shapes, [string]$name) {
    $g = $s.Shapes.Range([object[]][string[]]@($shapes | ForEach-Object { $_.Name })).Group()
    if ($name) { $g.Name = $name }
    return $g
}
function Chili($s, [double]$x, [double]$y, [double]$size, [string]$fill, [double]$transp = 0) {
    $k = $size / 20
    $b = Path $s $x $y $k @(@('M', 13, 5), @('C', 17, 6, 18, 10, 15.5, 14), @('C', 13, 18, 8, 19.5, 3, 19), @('C', 7, 17, 10, 13.5, 10.5, 9), @('C', 11, 6.5, 11.5, 5, 13, 5)) $fill
    $t = Path $s $x $y $k @(@('M', 12.6, 5.6), @('C', 12.6, 3.6, 13.8, 2.1, 15.8, 1.5)) '' $fill (1.6 * $k)
    if ($transp) { $b.Fill.Transparency = $transp; $t.Line.Transparency = $transp }
    return GroupShapes $s @($b, $t) "Chili $((++$script:uid))"  # names must be unique on a slide for Shapes.Range
}
function Heat($s, [double]$x, [double]$y, [double]$size, [int]$n) {
    $list = @()
    for ($i = 0; $i -lt 5; $i++) {
        $list += $(if ($i -lt $n) { Chili $s ($x + $i * $size * 1.15) $y $size $CHILI } else { Chili $s ($x + $i * $size * 1.15) $y $size $INK 0.78 })
    }
    return GroupShapes $s $list "Heat $n of 5 #$((++$script:uid))"
}
function ArcPts([double]$a0, [double]$a1, [int]$n) {  # points on the 100-unit circle, angles in degrees, y down
    $pts = @()
    for ($i = 1; $i -le $n; $i++) {
        $a = ($a0 + ($a1 - $a0) * $i / $n) * [math]::PI / 180
        $pts += , @('L', (50 + 50 * [math]::Cos($a)), (50 + 50 * [math]::Sin($a)))
    }
    return , $pts
}
function Mark($s, [double]$x, [double]$y, [double]$d, [string]$outline = $INK) {
    # brand mark: a chili over two hills in a circle; the hills end on the circle so no clipping is needed
    $k = $d / 100
    $ring = Box $s $x $y $d $d $INK 9
    $back = Path $s $x $y $k (@(@('M', 4.2, 70), @('C', 20, 58, 36, 58, 54, 68), @('C', 70, 76, 86, 72, 98.3, 63)) + (ArcPts 15 156.4 16)) $MANGO
    $front = Path $s $x $y $k (@(@('M', 12.44, 83), @('C', 31, 74, 47, 78, 62, 85), @('C', 72, 89.5, 80, 88.5, 85.7, 85)) + (ArcPts 44.4 138.7 12)) $CHILI
    $edge = $s.Shapes.AddShape(9, $x + 2 * $k, $y + 2 * $k, 96 * $k, 96 * $k)
    $edge.Fill.Visible = 0; $edge.Line.ForeColor.RGB = (C $outline); $edge.Line.Weight = 4 * $k; $edge.Shadow.Visible = 0
    $pep = Chili $s ($x + 21 * $k) ($y + 12 * $k) (56 * $k) $CREAM
    return GroupShapes $s @($ring, $back, $front, $edge, $pep) 'Logo mark'
}
function Hills($s, [double]$y, [double]$amp, [string]$fill, [switch]$Mirror) {
    $W = 960
    $p = @(@(0, $y), @(($W * .18), ($y - $amp)), @(($W * .36), ($y - $amp)), @(($W * .55), ($y - $amp * .15)),
        @(($W * .72), ($y + $amp * .55)), @(($W * .86), ($y - $amp * .25)), @($W, ($y - $amp * .6)))
    if ($Mirror) { $p = $p | ForEach-Object { , @(($W - $_[0]), $_[1]) } }
    $end = $(if ($Mirror) { 0 } else { $W }); $start = $W - $end
    return Path $s 0 0 1 @(@('M', $p[0][0], $p[0][1]), @('C', $p[1][0], $p[1][1], $p[2][0], $p[2][1], $p[3][0], $p[3][1]),
        @('C', $p[4][0], $p[4][1], $p[5][0], $p[5][1], $p[6][0], $p[6][1]), @('L', $end, 540), @('L', $start, 540), @('L', $p[0][0], $p[0][1])) $fill
}
function Bottle($s, [double]$cx, [double]$top, [double]$h, $sc, [string]$cap = $INK) {
    $w = $h * 0.36; $L = $cx - $w / 2; $R = $cx + $w / 2; $nl = $cx - $w * 0.15; $nr = $cx + $w * 0.15
    $bot = $top + $h; $cr = $w * 0.14  # not $r: PowerShell names ignore case, $r would overwrite $R
    $y1 = $top + $h * 0.11; $y2 = $top + $h * 0.40; $y3 = $top + $h * 0.47; $y4 = $top + $h * 0.57
    $ly = $top + $h * 0.615; $lh = $h * 0.30
    $parts = @(
        (Box $s ($cx - $w * .62) ($bot - $h * .022) ($w * 1.24) ($h * .044) '000000' 9 0.82),
        (Path $s 0 0 1 @(@('M', $nl, $y1), @('L', $nl, $y2), @('C', $nl, ($y3 + $h * .02), $L, $y3, $L, $y4), @('L', $L, ($bot - $cr)),
                @('C', $L, ($bot - $cr / 3), ($L + $cr / 3), $bot, ($L + $cr), $bot), @('L', ($R - $cr), $bot),
                @('C', ($R - $cr / 3), $bot, $R, ($bot - $cr / 3), $R, ($bot - $cr)), @('L', $R, $y4),
                @('C', $R, $y3, $nr, ($y3 + $h * .02), $nr, $y2), @('L', $nr, $y1), @('L', $nl, $y1)) $sc.Glass),
        (Box $s ($L + $w * .1) ($ly + $lh + $h * .012) ($w * .07) ($bot - $ly - $lh - $h * .04) 'FFFFFF' 5 0.72),
        (Box $s ($nl + $w * .045) ($y1 + $h * .03) ($w * .045) ($y2 - $y1 - $h * .02) 'FFFFFF' 5 0.72),
        (Box $s ($cx - $w * .21) $top ($w * .42) ($h * .115) $cap 5 0 0.28),
        (Box $s $L $ly $w $lh $CREAM),
        (Box $s $L ($ly + $lh * .04) $w ($lh * .2) $sc.Color)
    )
    $band = $(if ($sc.Color -eq $MANGO) { $INK } else { $CREAM })
    $parts += Txt $s $L ($ly + $lh * .065) $w ($lh * .15) 'TINDERVALE' ($lh * .09) $band -Bold -Align 2 -Spacing ($lh * .02)
    $parts += Txt $s ($L - 4) ($ly + $lh * .29) ($w + 8) ($lh * .46) ($sc.Name -replace ' ', "`r") ($lh * .185) $INK -font $SERIF -Bold -Align 2 -Line 0.92
    $hs = $lh * .105
    $parts += Heat $s ($cx - $hs * 5.6 / 2) ($ly + $lh * .78) $hs $sc.Heat
    return GroupShapes $s $parts ('Bottle - ' + $sc.Name)
}
function Page($s, [int]$n, [string]$kicker, [string]$title) {
    $s.FollowMasterBackground = 0
    $s.Background.Fill.Solid(); $s.Background.Fill.ForeColor.RGB = (C $CREAM)
    $null = Txt $s 56 38 600 16 $kicker 11 $CHILI -Bold -Spacing 2.5
    $null = Txt $s 56 58 848 44 $title 30 $INK -font $SERIF -Bold
    $null = Txt $s 56 508 640 14 'Tindervale Pepper Co.  ·  Wholesale guide  ·  Fictional brand for a design portfolio' 9 $MUTED
    $null = Txt $s 864 508 40 14 ('{0:D2}' -f $n) 9 $MUTED -Align 3
}

$ppt = New-Object -ComObject PowerPoint.Application
$started = (Get-Process POWERPNT | Select-Object -First 1).Id
Write-Output "started PowerPoint pid $started (no window)"
$pres = $ppt.Presentations.Add(0)  # WithWindow = false
try {
    $pres.PageSetup.SlideWidth = 960
    $pres.PageSetup.SlideHeight = 540

    # 1 cover
    $s = $pres.Slides.Add(1, 12)
    $s.FollowMasterBackground = 0; $s.Background.Fill.Solid(); $s.Background.Fill.ForeColor.RGB = (C $INK)
    $null = Box $s 600 24 440 440 '3D2B22' 9
    $null = Hills $s 466 40 $MANGO
    $null = Hills $s 494 30 $CREAM
    for ($i = 0; $i -lt 3; $i++) { $null = Bottle $s (628 + 112 * $i) 222 270 $SAUCES[$i] }
    $null = Mark $s 56 48 56 $CREAM
    $null = Txt $s 52 124 560 80 'Tindervale' 64 $CREAM -font $SERIF -Bold
    $null = Txt $s 58 204 400 22 'PEPPER CO.' 15 $MANGO -font $SEMI -Spacing 6
    $null = Box $s 58 244 56 4 $MANGO
    $null = Txt $s 56 260 520 80 "Wholesale guide for`rindependent shops" 28 $CREAM -font $SERIF -Italic -Line 1.0
    $null = Txt $s 58 346 480 22 'Three small-batch hot sauces, ready for your shelf.' 15 'D9CDBE'
    $null = Txt $s 58 512 600 14 'Fictional brand made for a design portfolio' 9 $MUTED

    # 2 who we are
    $s = $pres.Slides.Add(2, 12)
    Page $s 2 'WHO WE ARE' 'Small-batch hot sauce from Anytown'
    $null = Txt $s 56 124 380 150 'Three everyday hot sauces, cooked in small batches and made for real food, not dares.' 24 $INK -font $SERIF -Italic -Line 1.12
    for ($i = 0; $i -lt 3; $i++) { $null = Bottle $s (112 + 104 * $i) 300 170 $SAUCES[$i] }
    $rows = @(
        @('Short ingredient lists', 'Peppers, vegetables, fruit, vinegar and salt. No thickeners and no added colours.'),
        @('Cooked in small batches', 'Each batch is cooked, bottled and labelled by hand in our Anytown kitchen.'),
        @('A heat for every customer', 'Mild, medium and hot, so shoppers can start gentle and work up the scale.')
    )
    for ($i = 0; $i -lt 3; $i++) {
        $y = 132 + 112 * $i
        $c = Box $s 492 $y 44 44 $SAUCES[$i].Color 9
        $c.TextFrame.TextRange.Text = [string]($i + 1)
        $c.TextFrame.TextRange.Font.Name = $SERIF; $c.TextFrame.TextRange.Font.Bold = -1; $c.TextFrame.TextRange.Font.Size = 20
        $c.TextFrame.TextRange.Font.Color.RGB = (C $(if ($i -eq 2) { $INK } else { $CREAM }))
        $c.TextFrame.MarginLeft = 0; $c.TextFrame.MarginRight = 0
        $null = Txt $s 556 ($y + 2) 350 24 $rows[$i][0] 18 $INK -font $SEMI
        $null = Txt $s 556 ($y + 30) 350 48 $rows[$i][1] 13 $BODY -Line 1.15
    }

    # 3 the line
    $s = $pres.Slides.Add(3, 12)
    Page $s 3 'THE LINE' 'Three sauces, one shelf'
    for ($i = 0; $i -lt 3; $i++) {
        $sc = $SAUCES[$i]; $cx = 180 + 300 * $i
        $null = Box $s ($cx - 132) 116 264 376 $PAPER 5
        $null = Bottle $s $cx 130 214 $sc
        $null = Txt $s ($cx - 125) 360 250 26 $sc.Name 19 $INK -font $SERIF -Bold -Align 2
        $null = Heat $s ($cx - 13 * 5.6 / 2) 392 13 $sc.Heat
        $lvl = $(if ($sc.Color -eq $MANGO) { 'B8650A' } else { $sc.Color })
        $null = Txt $s ($cx - 125) 412 250 16 ('NO. {0}  ·  {1}' -f $sc.No, $sc.Level) 10 $lvl -Bold -Align 2 -Spacing 2
        $null = Txt $s ($cx - 120) 436 240 20 $sc.Notes 12.5 $INK -Align 2
        $null = Txt $s ($cx - 120) 458 240 20 ('Try it on ' + $sc.Try) 11.5 $MUTED -Italic -Align 2
    }

    # 4 pricing (native table)
    $s = $pres.Slides.Add(4, 12)
    Page $s 4 'WHOLESALE PRICING' 'Simple terms for small shops'
    $data = @(
        @('Product', 'Pack', 'Wholesale', 'Suggested retail'),
        @('No. 1 Green Tomatillo', '12 x 5 fl oz', '$5.50 / bottle', '$9.99'),
        @('No. 2 Smoky Chipotle', '12 x 5 fl oz', '$5.50 / bottle', '$9.99'),
        @('No. 3 Mango Habanero', '12 x 5 fl oz', '$5.75 / bottle', '$10.49'),
        @('Trio gift box', '6 boxes of 3', '$16.00 / box', '$28.00')
    )
    $tshape = $s.Shapes.AddTable(5, 4, 56, 124, 580, 230)
    $tshape.Name = 'Price table'
    $tbl = $tshape.Table
    $tbl.ApplyStyle('{2D5ABB26-0587-4C30-8999-92F81FD0307C}', $false)  # "No Style, No Grid": colours set below
    $widths = @(206, 118, 128, 128)
    for ($c = 1; $c -le 4; $c++) { $tbl.Columns.Item($c).Width = $widths[$c - 1] }
    for ($r = 1; $r -le 5; $r++) {
        $tbl.Rows.Item($r).Height = $(if ($r -eq 1) { 38 } else { 46 })
        for ($c = 1; $c -le 4; $c++) {
            $cell = $tbl.Cell($r, $c).Shape
            $cell.Fill.Solid()
            $cell.Fill.ForeColor.RGB = (C $(if ($r -eq 1) { $INK } elseif ($r % 2 -eq 0) { $PAPER } else { $SAND }))
            $tf = $cell.TextFrame
            $tf.MarginLeft = 12; $tf.MarginRight = 8; $tf.VerticalAnchor = 3
            $tf.TextRange.Text = $data[$r - 1][$c - 1]
            $tf.TextRange.Font.Name = $(if ($r -eq 1 -or $c -eq 1) { $SEMI } else { $SANS })
            $tf.TextRange.Font.Size = $(if ($r -eq 1) { 12 } else { 13 })
            $tf.TextRange.Font.Bold = 0
            $tf.TextRange.Font.Color.RGB = (C $(if ($r -eq 1) { $CREAM } else { $INK }))
            $tf.TextRange.LanguageID = 1033
        }
    }
    $null = Box $s 56 372 580 64 $SAND 5
    $null = Txt $s 76 384 540 44 "At the suggested retail prices your margin is 43–45%.`rMix any products in a case." 13.5 $INK -Line 1.2
    $null = Txt $s 56 452 580 18 'Sample prices and terms for a fictional brand.' 10 $MUTED -Italic
    $terms = @(@('Minimum first order', '2 cases, mix and match'), @('Free shipping', 'On orders of 6 cases or more'), @('Reorders', 'No minimum after the first order'))
    for ($i = 0; $i -lt 3; $i++) {
        $y = 124 + 84 * $i
        $null = Box $s 664 $y 240 70 $PAPER 5
        $null = Box $s 664 $y 6 70 $CHILI
        $null = Txt $s 686 ($y + 13) 210 22 $terms[$i][0] 15 $INK -font $SEMI
        $null = Txt $s 686 ($y + 38) 210 20 $terms[$i][1] 12.5 $BODY
    }

    # 5 stockist support
    $s = $pres.Slides.Add(5, 12)
    Page $s 5 'WHAT YOU GET' 'Help selling it, not just bottles'
    $cards = @(
        @('Counter display', 'Holds 12 bottles next to the till. Free with orders of 3 cases or more.'),
        @('Tasting kit', 'Sample bottles, spoons and a heat guide card for weekend tastings.'),
        @('Shelf talkers', 'Clip-on cards with the heat scale, so customers can choose without asking.'),
        @('Social posts', 'Ready-made posts and stories that tell your customers you stock us.')
    )
    $tints = @('E7D3B0', 'D9E4CF', 'F3D2C8', 'F8DDB5')
    for ($i = 0; $i -lt 4; $i++) {
        $x = 56 + 218 * $i; $cx = $x + 100
        $null = Box $s $x 122 200 262 $PAPER 5
        $null = Box $s ($cx - 40) 146 80 80 $tints[$i] 9
        switch ($i) {
            0 { $null = Box $s ($cx - 26) 202 52 8 $SMOKE 5
                for ($j = 0; $j -lt 3; $j++) { $null = Box $s ($cx - 21 + 15 * $j) 168 12 34 @($LEAF, $SMOKE, $MANGO)[$j] 5 } }
            1 { $sp = Box $s ($cx - 6) 160 16 22 $INK 9; $hd = Box $s ($cx - 1.5) 178 6 34 $INK 5
                $null = GroupShapes $s @($sp, $hd) 'Spoon' }
            2 { $null = Box $s ($cx - 26) 166 52 40 $CREAM 5
                $null = Heat $s ($cx - 12 * 5.6 / 2 * 0.62) 179 7.5 3 }
            3 { $ph = $s.Shapes.AddShape(5, $cx - 15, 156, 30, 56); $ph.Fill.Visible = 0; $ph.Line.ForeColor.RGB = (C $INK); $ph.Line.Weight = 3; $ph.Shadow.Visible = 0
                $null = Box $s ($cx - 9) 172 18 18 $CHILI 5 }
        }
        $null = Txt $s ($x + 20) 246 160 24 $cards[$i][0] 17 $INK -font $SEMI
        $null = Txt $s ($x + 20) 278 160 96 $cards[$i][1] 13 $BODY -Line 1.18
    }
    $note = Box $s 56 404 848 58 $SAND 5
    $note.TextFrame.TextRange.Text = 'All of it comes with your order at no extra cost.'
    $note.TextFrame.TextRange.Font.Name = $SEMI; $note.TextFrame.TextRange.Font.Size = 16
    $note.TextFrame.TextRange.Font.Color.RGB = (C $INK); $note.TextFrame.TextRange.LanguageID = 1033

    # 6 ordering
    $s = $pres.Slides.Add(6, 12)
    Page $s 6 'HOW ORDERING WORKS' 'From email to shelf in about a week'
    $steps = @(
        @('1  Email your order', $INK, 'Send it to wholesale@example.com with your shop name and address.'),
        @('2  We confirm', $SMOKE, 'You get a confirmation and an invoice within one business day.'),
        @('3  We ship', $CHILI, 'Packed and shipped in 3–5 business days, with tracking.'),
        @('4  Restock', $MANGO, 'Reorder any size, any time. No minimum after the first order.')
    )
    for ($i = 0; $i -lt 4; $i++) {
        $x = 56 + 212 * $i
        $sh = Box $s $x 140 222 76 $steps[$i][1] $(if ($i -eq 0) { 51 } else { 52 })
        $tf = $sh.TextFrame; $tf.MarginLeft = 4; $tf.MarginRight = 4; $tf.VerticalAnchor = 3; $tf.WordWrap = 0  # chevron text area is narrow
        $tf.TextRange.Text = $steps[$i][0]
        $tf.TextRange.Font.Name = $SEMI; $tf.TextRange.Font.Size = 16; $tf.TextRange.ParagraphFormat.Alignment = 2
        $tf.TextRange.Font.Color.RGB = (C $(if ($i -eq 3) { $INK } else { $CREAM })); $tf.TextRange.LanguageID = 1033
        $null = Txt $s ($x + 18) 238 180 80 $steps[$i][2] 13.5 $BODY -Line 1.18
    }
    $note = Box $s 56 372 848 64 $PAPER 5
    $note.TextFrame.TextRange.Text = 'New to us? Ask for a tasting kit before your first order.'
    $note.TextFrame.TextRange.Font.Name = $SEMI; $note.TextFrame.TextRange.Font.Size = 16
    $note.TextFrame.TextRange.Font.Color.RGB = (C $INK); $note.TextFrame.TextRange.LanguageID = 1033

    # 7 contact
    $s = $pres.Slides.Add(7, 12)
    $s.FollowMasterBackground = 0; $s.Background.Fill.Solid(); $s.Background.Fill.ForeColor.RGB = (C $INK)
    $null = Hills $s 478 40 $MANGO
    $null = Hills $s 506 28 $CHILI -Mirror
    $null = Mark $s 640 92 250 $CREAM
    $null = Txt $s 56 120 540 130 "Let's put some heat`ron your shelf." 44 $CREAM -font $SERIF -Bold -Line 1.0
    $lines = @('wholesale@example.com', '(555) 555-0147', 'Sample Road, Anytown')
    for ($i = 0; $i -lt 3; $i++) {
        $null = Chili $s 58 (276 + 36 * $i) 18 $MANGO
        $null = Txt $s 88 (274 + 36 * $i) 400 26 $lines[$i] 18 $CREAM
    }
    $null = Txt $s 58 514 700 14 'Fictional brand made for a design portfolio. Prices and terms are samples.' 9 $CREAM

    $pres.RemoveDocumentInformation(99)  # creator, last modified by, comments
    $pres.SaveAs((Join-Path $out 'wholesale-deck.pptx'), 24)
    $pres.SaveAs((Join-Path $out 'wholesale-deck.pdf'), 32)
    for ($i = 1; $i -le $pres.Slides.Count; $i++) {
        $pres.Slides.Item($i).Export((Join-Path $out ("slide-{0}.png" -f $i)), 'PNG', 1920, 1080)
    }
    Write-Output ("saved {0} slides" -f $pres.Slides.Count)
}
finally {
    $pres.Close()
    if ($ppt.Presentations.Count -eq 0 -and -not $ppt.Visible) { $ppt.Quit() }
    else { Write-Output 'PowerPoint has other files open now; leaving it running' }
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($ppt)
}
python -I (Join-Path $PSScriptRoot 'build.py') deck
if ($LASTEXITCODE -ne 0) { throw 'build.py deck failed' }
