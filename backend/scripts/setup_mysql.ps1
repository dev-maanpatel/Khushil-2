# Downloads the official MySQL 8.4 ZIP and prepares it in your user folder.
# No administrator rights are needed. Existing data is never touched.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'  # makes the download much faster
$version = '8.4.11'
$folder = Join-Path $HOME 'ResolveIQ-MySQL'
$base = Join-Path $folder "mysql-$version-winx64"
$data = Join-Path $folder 'data'
$ini = Join-Path $folder 'my.ini'

New-Item -ItemType Directory -Force $folder | Out-Null
if (-not (Test-Path "$base\bin\mysqld.exe")) {
    $zip = Join-Path $folder 'mysql.zip'
    Write-Output "Downloading MySQL $version from Oracle..."
    Invoke-WebRequest -UseBasicParsing "https://cdn.mysql.com/archives/mysql-8.4/mysql-$version-winx64.zip" -OutFile $zip
    Write-Output 'Unpacking...'
    tar.exe -xf $zip -C $folder
    if ($LASTEXITCODE -ne 0) { throw 'The ZIP file could not be unpacked.' }
    Remove-Item $zip
}
# Stop if the program was not signed by Oracle.
$signature = Get-AuthenticodeSignature "$base\bin\mysqld.exe"
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Oracle') {
    throw "mysqld.exe is not signed by Oracle (status: $($signature.Status))."
}

if (Test-Path $data) {
    Write-Output 'The database folder already exists, so it was left unchanged.'
}
else {
    [IO.File]::WriteAllLines($ini, @(
        '[mysqld]'
        "basedir=$($base.Replace('\', '/'))"
        "datadir=$($data.Replace('\', '/'))"
        'port=3306'
        'bind-address=127.0.0.1'
        'mysqlx=0'
        'character-set-server=utf8mb4'
        'collation-server=utf8mb4_0900_ai_ci'
    ))
    # Creates root without a password. setup_database.py sets one in the next step.
    # cmd is used because MySQL writes normal messages to the error stream.
    cmd /c "`"$base\bin\mysqld.exe`" --defaults-file=`"$ini`" --initialize-insecure --console 2>&1"
    if ($LASTEXITCODE -ne 0) { throw 'MySQL could not create its data folder.' }
}
Write-Output "MySQL is ready in $folder. Start it with start_mysql.bat."
