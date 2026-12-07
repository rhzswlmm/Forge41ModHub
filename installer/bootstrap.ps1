param(
    [Parameter(Mandatory = $true)][string]$InstallDir
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Owner = 'rhzswlmm'
$Repo = 'Forge41ModHub'
$Headers = @{ 'User-Agent' = 'Forge41ModHub-Setup' }

Write-Output "查询最新版本：https://github.com/$Owner/$Repo/releases/latest"
$release = Invoke-RestMethod -Uri "https://api.github.com/repos/$Owner/$Repo/releases/latest" `
    -Headers $Headers -UseBasicParsing
$asset = $release.assets | Where-Object { $_.name -eq 'Forge41ModHub-update.zip' } | Select-Object -First 1
if (-not $asset) {
    throw "最新 Release（$($release.tag_name)）里没有 Forge41ModHub-update.zip"
}
Write-Output "最新版本：$($release.tag_name)"

$tmp = Join-Path $env:TEMP ("Forge41ModHub-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp -Force | Out-Null
try {
    $zip = Join-Path $tmp 'update.zip'
    Write-Output "下载程序文件…"
    Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $zip -UseBasicParsing -Headers $Headers

    if ($asset.digest -and $asset.digest.StartsWith('sha256:')) {
        $want = $asset.digest.Substring(7).ToLower()
        $got = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLower()
        if ($got -ne $want) {
            throw "更新包校验失败：期望 $want，实际 $got"
        }
    }

    $stage = Join-Path $tmp 'stage'
    Expand-Archive -LiteralPath $zip -DestinationPath $stage -Force

    $serverDir = Join-Path $InstallDir '网站本地服务器'
    New-Item -ItemType Directory -Path $serverDir -Force | Out-Null
    Copy-Item -Path (Join-Path $stage '*') -Destination $serverDir -Recurse -Force
    Write-Output "程序文件已写入：$serverDir"

    $dataDir = Join-Path $InstallDir '网站快照数据\网站数据'
    New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
    foreach ($name in @('mods.json', 'oddba_mods.json', 'descriptions.json')) {
        Write-Output "下载数据：$name"
        Invoke-WebRequest -Uri "https://raw.githubusercontent.com/$Owner/$Repo/main/data/$name" `
            -OutFile (Join-Path $dataDir $name) -UseBasicParsing -Headers $Headers
    }
    Write-Output "安装完成：$($release.tag_name)"
}
finally {
    Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
