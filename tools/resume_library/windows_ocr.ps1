param([Parameter(Mandatory=$true)][string]$Manifest)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapTransform, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult, Windows.Media.Ocr, ContentType=WindowsRuntime]
$signature = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation' + [char]96 + '1'
} | Select-Object -First 1

function Receive-OcrOperation($Operation, [Type]$ResultType) {
    $task = $signature.MakeGenericMethod($ResultType).Invoke($null, @($Operation))
    $task.GetAwaiter().GetResult()
}

$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) { throw 'No Windows OCR recognizer for the active languages' }

function Read-ResumeImage([string]$ImagePath) {
  $file = Receive-OcrOperation ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImagePath)) ([Windows.Storage.StorageFile])
  $stream = Receive-OcrOperation ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  try {
    $decoder = Receive-OcrOperation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $transform = [Windows.Graphics.Imaging.BitmapTransform]::new()
    $limit = [Math]::Min(3200, [Windows.Media.Ocr.OcrEngine]::MaxImageDimension)
    $scale = [Math]::Min([Math]::Max(1, 1550 / $decoder.PixelWidth),
                         $limit / [Math]::Max($decoder.PixelWidth, $decoder.PixelHeight))
    $transform.ScaledWidth = [Math]::Max(1, [Math]::Round($decoder.PixelWidth * $scale))
    $transform.ScaledHeight = [Math]::Max(1, [Math]::Round($decoder.PixelHeight * $scale))
    $bitmap = Receive-OcrOperation ($decoder.GetSoftwareBitmapAsync(
        [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8,
        [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied, $transform,
        [Windows.Graphics.Imaging.ExifOrientationMode]::RespectExifOrientation,
        [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage
    )) ([Windows.Graphics.Imaging.SoftwareBitmap])
    try {
        $result = Receive-OcrOperation ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        foreach ($line in $result.Lines) {
            if (-not $line.Words.Count) { continue }
            $left = $bitmap.PixelWidth
            $top = $bitmap.PixelHeight
            $right = 0
            $bottom = 0
            foreach ($word in $line.Words) {
                $rect = $word.BoundingRect
                $left = [Math]::Min($left, $rect.Left)
                $top = [Math]::Min($top, $rect.Top)
                $right = [Math]::Max($right, $rect.Right)
                $bottom = [Math]::Max($bottom, $rect.Bottom)
            }
            $left /= $bitmap.PixelWidth
            $right /= $bitmap.PixelWidth
            $top /= $bitmap.PixelHeight
            $bottom /= $bitmap.PixelHeight
            [ordered]@{
                text=$line.Text
                confidence=$null
                box=@(@($left,$top),@($right,$top),@($right,$bottom),@($left,$bottom))
            }
        }
    } finally { $bitmap.Dispose() }
  } finally { $stream.Dispose() }
}

$entries = Get-Content -LiteralPath $Manifest -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($entry in $entries) {
    $result = [ordered]@{id=$entry.id; page=$entry.page; sha256=$entry.sha256; lines=@()}
    try {
        $result.lines = @(Read-ResumeImage $entry.path)
    } catch {
        $result.error = 'image_unreadable'
    }
    ConvertTo-Json -InputObject $result -Depth 8 -Compress
}
