# Rebuild the scanned price list as an editable Word file (real styles, table, numbered list, footer fields).
# Run: pwsh -NoProfile -File build_docx.ps1 sample   (needs Microsoft Word)
param([string]$OutDir)
$ErrorActionPreference = 'Stop'
$OutDir = (Resolve-Path $OutDir).Path   # Word would resolve a relative path against Documents
$docx = Join-Path $OutDir 'harbor-lane-price-list.docx'
$pdf = Join-Path $OutDir 'harbor-lane-price-list.pdf'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Add()
    $ps = $doc.PageSetup
    $ps.PageWidth = [single]612; $ps.PageHeight = [single]792
    $ps.TopMargin = [single]72; $ps.BottomMargin = [single]72; $ps.LeftMargin = [single]72; $ps.RightMargin = [single]72
    $mono = 'Courier New'
    function GetStyle($id) { $v = [object]$id; return $doc.Styles.Item([ref]$v) }   # Korean Word: built-in ids need [ref]
    function SetStyle($id, $size, $bold, $align, $before, $after) {
        $s = GetStyle $id
        $s.Font.Name = $mono; $s.Font.NameAscii = $mono; $s.Font.NameOther = $mono   # NameFarEast refuses a Latin font
        $s.Font.Size = [single]$size; $s.Font.Bold = $bold; $s.Font.Italic = 0; $s.Font.Color = 0
        $s.ParagraphFormat.Alignment = $align
        $s.ParagraphFormat.SpaceBefore = [single]$before; $s.ParagraphFormat.SpaceAfter = [single]$after
        $s.ParagraphFormat.LineSpacingRule = 0
        $s.ParagraphFormat.CharacterUnitFirstLineIndent = [single]0; $s.ParagraphFormat.CharacterUnitLeftIndent = [single]0
        $s.ParagraphFormat.FirstLineIndent = [single]0; $s.ParagraphFormat.LeftIndent = [single]0
        $s.LanguageID = 1033
    }
    SetStyle -1 10.5 0 0 0 6     # Normal
    SetStyle -63 15 1 1 0 2      # Title
    SetStyle -75 10 0 1 0 18     # Subtitle
    SetStyle -2 12 1 1 0 14      # Heading 1
    SetStyle -3 11 1 0 14 6      # Heading 2
    (GetStyle -63).Font.Spacing = [single]0
    (GetStyle -63).ParagraphFormat.Borders.Enable = 0

    $paras = @(
        @(-63, 'HARBOR LANE HARDWARE CO.'),
        @(-75, '412 Wharf Street - Port Ellery - Tel. 555-0148'),
        @(-2, 'SPRING PRICE LIST - EFFECTIVE MARCH 1, 1998'),
        @(-1, 'Prices below apply to counter and phone orders placed between March 1 and May 31, 1998. Contractor accounts receive the discount shown in Section 2. All prices are per unit unless noted.'),
        @(-3, '1. FASTENERS AND FITTINGS'),
        @(-1, '[TABLE]'),
        @(-3, '2. ORDERING TERMS'),
        @(-1, 'Phone orders received by 2:00 p.m. ship the same business day.'),
        @(-1, 'Orders over $50.00 ship free within the county.'),
        @(-1, 'Contractor accounts receive 8% off list prices on orders of $100.00 or more.'),
        @(-1, 'Returns are accepted within 30 days with the original receipt.')
    )
    $doc.Content.Text = (($paras | ForEach-Object { $_[1] }) -join "`r")
    for ($i = 0; $i -lt $paras.Count; $i++) { $doc.Paragraphs.Item($i + 1).Range.Style = [int]$paras[$i][0] }

    # numbered list 1) 2) 3) 4) with hanging indent
    $lt = $doc.ListTemplates.Add($false)
    $lv = $lt.ListLevels.Item(1)
    $lv.NumberFormat = '%1)'; $lv.NumberStyle = 0; $lv.StartAt = 1
    $lv.NumberPosition = [single]0; $lv.TextPosition = [single]25.2; $lv.TabPosition = [single]25.2; $lv.Alignment = 0
    $lv.Font.Name = $mono; $lv.Font.NameAscii = $mono; $lv.Font.NameOther = $mono; $lv.Font.NameBi = $mono; $lv.Font.Bold = 0
    $lr = $doc.Range($doc.Paragraphs.Item(8).Range.Start, $doc.Paragraphs.Item(11).Range.End)
    $lr.ListFormat.ApplyListTemplate($lt, $false)
    $lr.ParagraphFormat.SpaceAfter = [single]2
    $alv = $lr.ListFormat.ListTemplate.ListLevels.Item(1)
    $alv.Font.Name = $mono; $alv.Font.NameAscii = $mono; $alv.Font.NameOther = $mono
    $lr.Font.Name = $mono

    # the price table, replacing the [TABLE] placeholder paragraph
    $rows = @(
        @('Item No.', 'Description', 'Unit', 'Price'),
        @('HL-1021', 'Wood screws, #8 x 1-1/4", zinc', 'Box of 100', '$4.95'),
        @('HL-1034', 'Machine bolts, 3/8" x 2", hex', 'Box of 25', '$6.40'),
        @('HL-1052', 'Flat washers, 3/8", steel', 'Box of 100', '$3.15'),
        @('HL-1107', ('Copper elbow, 1/2", 90' + [char]0x00B0), 'Each', '$0.89'),
        @('HL-1118', 'PVC coupling, 3/4", Sch. 40', 'Each', '$0.42'),
        @('HL-1203', 'Hose clamp, 1-1/4", stainless', 'Each', '$1.10'),
        @('HL-1240', 'Picture hanger kit, 30 pc.', 'Kit', '$2.75'),
        @('HL-1306', 'Drywall anchors, #6, plastic', 'Bag of 50', '$3.60')
    )
    $pr = $doc.Paragraphs.Item(6).Range
    $pr.MoveEnd(1, -1) | Out-Null   # keep the paragraph mark, or the placeholder merges into the next heading
    $pr.Text = ''
    $t = $doc.Tables.Add($pr, $rows.Count, 4)
    $t.Range.Style = [int]-1
    $t.Borders.Enable = 1
    $widths = @(78, 222, 90, 78)
    for ($c = 1; $c -le 4; $c++) { $t.Columns.Item($c).Width = [single]$widths[$c - 1] }
    for ($r = 1; $r -le $rows.Count; $r++) {
        for ($c = 1; $c -le 4; $c++) {
            $cell = $t.Cell($r, $c)
            $cell.Range.Text = $rows[$r - 1][$c - 1]
            $cell.Range.Font.Size = [single]9.5
            $cell.Range.ParagraphFormat.SpaceAfter = [single]0
            $cell.VerticalAlignment = 1
            if ($c -eq 4) { $cell.Range.ParagraphFormat.Alignment = 2 }
        }
    }
    $t.Rows.Item(1).Range.Font.Bold = 1
    $t.Rows.Item(1).HeadingFormat = -1
    $t.Rows.Height = [single]18
    $t.TopPadding = [single]1; $t.BottomPadding = [single]1

    # footer with real page fields
    # (doc.Range() points into the main story, so footer insert points come from the footer range itself)
    $ft = $doc.Sections.Item(1).Footers.Item(1)
    $ft.Range.Text = 'Prices subject to change without notice.    Page '
    $ft.Range.Font.Name = $mono; $ft.Range.Font.Size = [single]9; $ft.Range.ParagraphFormat.Alignment = 1
    function FooterEnd { $r = $ft.Range; $r.MoveEnd(1, -1) | Out-Null; $r.Collapse(0); return $r }
    $ft.Range.Fields.Add((FooterEnd), 33) | Out-Null   # PAGE
    (FooterEnd).InsertAfter(' of ')
    $ft.Range.Fields.Add((FooterEnd), 26) | Out-Null   # NUMPAGES
    $ft.Range.Font.Name = $mono; $ft.Range.Font.Size = [single]9

    $doc.Content.LanguageID = 1033
    $doc.RemovePersonalInformation = $true   # no author or last-saved-by in the file
    $doc.SaveAs2($docx, 16)
    $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $false, $false, 0, $true, $true, $true)
    $doc.Close(0)
    "ok"
} finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
