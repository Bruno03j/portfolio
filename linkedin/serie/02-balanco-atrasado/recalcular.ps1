# Abre a planilha numa instância nova do Excel, recalcula tudo, salva e fecha só essa instância.
#   powershell -NoProfile -File recalcular.ps1 <caminho do .xlsx>
param([Parameter(Mandatory = $true)][string]$Arquivo)
$caminho = (Resolve-Path $Arquivo).Path
$xl = New-Object -ComObject Excel.Application
try {
    $xl.Visible = $false
    $xl.DisplayAlerts = $false
    $wb = $xl.Workbooks.Open($caminho)
    $xl.CalculateFull()
    $wb.Save()
    $wb.Close($false)
    "recalculado: $caminho"
}
finally {
    $xl.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl)
}
