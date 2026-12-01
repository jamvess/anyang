param([string]$In, [string]$OutDocx, [string]$OutPdf)
# Finish the generated docx in Word: build equations from UnicodeMath, insert the three TOCs, update fields, save, export PDF.
$ErrorActionPreference = "Stop"
$eq = @{
  "2.1" = 'p(L∣"ถูก")=(p(L)(1-p(S)))/(p(L)(1-p(S))+(1-p(L))p(G))';
  "2.2" = 'p(L∣"ผิด")=(p(L) p(S))/(p(L) p(S)+(1-p(L))(1-p(G)))';
  "2.3" = 'p(L_next)=p(L∣"คำตอบ")+(1-p(L∣"คำตอบ")) p(T)';
  "3.1" = 'r_t=(∑_e▒〖w_e⋅[t" ออกใน "e]〗)/(∑_e▒w_e )';
  "3.3" = '"ความพร้อม"=(∑_t▒〖r_t⋅m_(eff,t)〗)/(∑_t▒r_t )';
  "5.1" = 'g=("คะแนนหลัง"-"คะแนนก่อน")/("คะแนนเต็ม"-"คะแนนก่อน")'
}
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
  $doc = $w.Documents.Open($In, $false, $false, $false)
  function Find-Marker($text) {
    $r = $doc.Content
    $f = $r.Find
    $f.ClearFormatting()
    if ($f.Execute($text)) { return $r } else { throw "marker not found: $text" }
  }
  foreach ($k in $eq.Keys) {
    $r = Find-Marker ("⟦EQ:" + $k + "⟧")
    $r.Text = $eq[$k]
    $p = $r.Paragraphs.Item(1).Range
    $null = $p.MoveEnd(1, -1)
    $m = $doc.OMaths.Add($p)
    $m.OMaths.Item(1).BuildUp()
  }
  $r = Find-Marker "⟦TOC⟧"
  $r.Text = ""
  $null = $doc.TablesOfContents.Add($r, $true, 1, 2, $false, [Type]::Missing, $true, $true, [Type]::Missing, $true)
  foreach ($pair in @(@("⟦LOT⟧", "TableCaption,1"), @("⟦LOF⟧", "FigureCaption,1"))) {
    $r = Find-Marker $pair[0]
    $r.Text = ""
    $null = $doc.Fields.Add($r, -1, ('TOC \h \z \t "' + $pair[1] + '"'), $false)
  }
  foreach ($sid in @(-20, -21, -36)) {
    $st = $doc.Styles.Item($sid)
    $st.ParagraphFormat.SpaceBefore = 0
    $st.ParagraphFormat.SpaceAfter = 0
  }
  $doc.Fields.Update() | Out-Null
  foreach ($t in $doc.TablesOfContents) { $t.Update() }
  $doc.SaveAs2($OutDocx, 16)
  $pages = $doc.ComputeStatistics(2)
  if ($OutPdf) { $doc.ExportAsFixedFormat($OutPdf, 17) }
  "pages: $pages"
  $doc.Close($false)
} finally {
  $w.Quit()
}
