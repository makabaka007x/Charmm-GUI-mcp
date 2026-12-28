$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$commands = [Console]::In.ReadToEnd() | ConvertFrom-Json
$bitmap = [Drawing.Bitmap]::new(1440, 860)
$graphics = [Drawing.Graphics]::FromImage($bitmap)
$format = [Drawing.StringFormat]::GenericTypographic.Clone()

function Convert-Color([string] $Value) {
    return [Drawing.ColorTranslator]::FromHtml($Value)
}

try {
    $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $graphics.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $graphics.Clear((Convert-Color '#EFF4F6'))
    foreach ($command in $commands) {
        $brush = $null
        $pen = $null
        $font = $null
        try {
            if ($command.fill) { $brush = [Drawing.SolidBrush]::new((Convert-Color $command.fill)) }
            if ($command.outline) { $pen = [Drawing.Pen]::new((Convert-Color $command.outline), [single] $command.width) }
            if ($command.kind -eq 'text') {
                $style = [Drawing.FontStyle]::Regular
                if ($command.bold) { $style = [Drawing.FontStyle]::Bold }
                $font = [Drawing.Font]::new('Segoe UI',[single] $command.size,$style,[Drawing.GraphicsUnit]::Pixel)
                $value = [string] $command.text
                $measured = $graphics.MeasureString($value,$font,3000,$format)
                if ($command.max_width -and $measured.Width -gt $command.max_width) {
                    $remaining = $value
                    while ($remaining.Length -gt 0 -and $measured.Width -gt $command.max_width) {
                        $remaining = $remaining.Substring(0,$remaining.Length - 1)
                        $value = $remaining.TrimEnd() + '...'
                        $measured = $graphics.MeasureString($value,$font,3000,$format)
                    }
                }
                $x = [single] $command.xy[0]
                $y = [single] $command.xy[1]
                if ($command.anchor[0] -eq 'm') { $x -= $measured.Width / 2 }
                if ($command.anchor[0] -eq 'r') { $x -= $measured.Width }
                if ($command.anchor[1] -eq 'm') { $y -= $measured.Height / 2 }
                $graphics.DrawString($value,$font,$brush,$x,$y,$format)
                continue
            }

            $x,$y,$right,$bottom = [single[]] $command.bounds
            $width = [single] ($right - $x)
            $height = [single] ($bottom - $y)
            switch ($command.kind) {
                'rectangle' {
                    if ($brush) { $graphics.FillRectangle($brush,$x,$y,$width,$height) }
                    if ($pen) { $graphics.DrawRectangle($pen,$x,$y,$width,$height) }
                }
                'ellipse' {
                    if ($brush) { $graphics.FillEllipse($brush,$x,$y,$width,$height) }
                    if ($pen) { $graphics.DrawEllipse($pen,$x,$y,$width,$height) }
                }
                'line' {
                    $pen = [Drawing.Pen]::new((Convert-Color $command.fill),[single] $command.width)
                    $graphics.DrawLine($pen,$x,$y,$right,$bottom)
                }
            }
        } finally {
            if ($font) { $font.Dispose() }
            if ($pen) { $pen.Dispose() }
            if ($brush) { $brush.Dispose() }
        }
    }
    $stream = [IO.MemoryStream]::new()
    try {
        $bitmap.Save($stream,[Drawing.Imaging.ImageFormat]::Png)
        $stream.Position = 0
        $output = [Console]::OpenStandardOutput()
        $stream.CopyTo($output)
        $output.Flush()
    } finally {
        $stream.Dispose()
    }
} finally {
    $format.Dispose()
    $graphics.Dispose()
    $bitmap.Dispose()
}
