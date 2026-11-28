param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9.-]*$')][string]$PiAddress,
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9_][A-Za-z0-9_.-]*$')][string]$PiLogin
)
$ErrorActionPreference = 'Stop'
$Host.UI.RawUI.WindowTitle = 'Skala SSH key setup'
$sshDir = Join-Path $env:USERPROFILE '.ssh'
$key = Join-Path $sshDir 'id_ed25519_skala'
$ssh = (Get-Command ssh.exe).Source
$keygen = (Get-Command ssh-keygen.exe).Source
New-Item -ItemType Directory -Force $sshDir | Out-Null

if (-not (Test-Path $key) -and -not (Test-Path "$key.pub")) {
    # ProcessStartInfo preserves the empty passphrase argument in PowerShell 5.1.
    $start = [System.Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $keygen
    $start.Arguments = '-q -t ed25519 -f "' + $key + '" -N "" -C skala-workstation'
    $start.UseShellExecute = $false
    $process = [System.Diagnostics.Process]::Start($start)
    $process.WaitForExit()
    if ($process.ExitCode -ne 0) { throw 'SSH key generation failed.' }
} elseif (-not (Test-Path $key) -or -not (Test-Path "$key.pub")) {
    throw 'The dedicated key pair is incomplete; existing files were preserved.'
}

$public = (Get-Content -Raw "$key.pub").Trim()
if ($public -notmatch '^ssh-ed25519 ([A-Za-z0-9+/=]+)(?:\s.*)?$') {
    throw 'The dedicated public key is not an Ed25519 key.'
}
$public = 'ssh-ed25519 ' + $Matches[1] + ' skala-workstation'
$install = @'
set -eu
umask 077
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
keys="$HOME/.ssh/authorized_keys"
touch "$keys"
chmod 600 "$keys"
key='PUBLIC_KEY'
if ! grep -qxF "$key" "$keys"; then
    printf '\n%s\n' "$key" >> "$keys"
fi
printf 'Skala workstation public key installed.\n'
'@
$install = $install.Replace('PUBLIC_KEY', $public).Replace("`r", '')
$encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($install))
$target = "${PiLogin}@${PiAddress}"
Write-Host "Installing the public key on $target."
Write-Host 'The first connection may ask to confirm the host key and enter the Pi password.'
Write-Host 'The private key remains in the Windows .ssh directory.'
& $ssh -i $key -o IdentitiesOnly=yes -o ConnectTimeout=10 $target "printf %s $encoded | base64 -d | sh"
if ($LASTEXITCODE -ne 0) { throw 'Public key installation did not complete. Existing keys were preserved.' }

& $ssh -i $key -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10 $target 'printf "SSH_KEY_LOGIN_OK\n"; hostname; id -un'
if ($LASTEXITCODE -ne 0) { throw 'The passwordless login check failed; no connection profile was written.' }

# A separate profile leaves the default SSH configuration unchanged.
$profile = Join-Path $sshDir 'skala_config'
$content = @"
Host skala
    HostName $PiAddress
    User $PiLogin
    IdentityFile ~/.ssh/id_ed25519_skala
    IdentitiesOnly yes
    PreferredAuthentications publickey
    BatchMode yes
    ServerAliveInterval 15
    ServerAliveCountMax 3
"@
[IO.File]::WriteAllText($profile, $content + "`n", [Text.UTF8Encoding]::new($false))
Write-Host 'Passwordless SSH verified. Open a shell with:'
Write-Host 'ssh -F "$env:USERPROFILE\.ssh\skala_config" skala'
Write-Host 'Open the Foxglove tunnel with:'
Write-Host 'ssh -F "$env:USERPROFILE\.ssh\skala_config" -N -T -o ExitOnForwardFailure=yes -L 127.0.0.1:18767:127.0.0.1:8765 skala'
