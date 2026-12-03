param(
    [string]$StagingRoot = $env:TEMP
)

$ErrorActionPreference = 'Stop'
$resolvedRoot = (Resolve-Path -LiteralPath $StagingRoot).Path
if ($resolvedRoot -match '[^\x00-\x7F]') {
    throw 'Укажите через -StagingRoot существующую папку с латинским путём.'
}
$stage = Join-Path $resolvedRoot ("planner-android-" + [guid]::NewGuid().ToString('N').Substring(0, 10))
New-Item -ItemType Directory -Path (Join-Path $stage 'app') | Out-Null
foreach ($file in @('settings.gradle', 'gradle.properties', 'gradlew.bat', 'gradlew')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination $stage
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'gradle') -Destination $stage -Recurse
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'app/build.gradle') -Destination (Join-Path $stage 'app')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'app/src') -Destination (Join-Path $stage 'app') -Recurse
$localProperties = Join-Path $PSScriptRoot 'local.properties'
if (Test-Path -LiteralPath $localProperties) {
    Copy-Item -LiteralPath $localProperties -Destination $stage
}
if (-not $env:ANDROID_HOME -and -not (Test-Path -LiteralPath $localProperties)) {
    $defaultSdk = Join-Path $env:LOCALAPPDATA 'Android/Sdk'
    if (Test-Path -LiteralPath $defaultSdk) {
        $env:ANDROID_HOME = $defaultSdk
    }
}

Push-Location -LiteralPath $stage
try {
    & .\gradlew.bat :app:testDebugUnitTest :app:assembleDebug :app:assembleDebugAndroidTest
    if ($LASTEXITCODE -ne 0) {
        throw "Gradle завершился с кодом $LASTEXITCODE. Журналы и сборка находятся в $stage."
    }
} finally {
    Pop-Location
}

$outputs = @{
    'app/build/outputs/apk/debug/app-debug.apk' = 'app/build/outputs/apk/debug'
    'app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk' = 'app/build/outputs/apk/androidTest/debug'
}
foreach ($entry in $outputs.GetEnumerator()) {
    $destination = Join-Path $PSScriptRoot $entry.Value
    New-Item -ItemType Directory -Path $destination -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $stage $entry.Key) -Destination $destination -Force
}
Write-Output "Сборка, APK и отчёт JVM-тестов находятся в $stage."
