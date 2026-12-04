# PetCare CRM - 1-Click Clean Deployment Script
# Task T51 (Day 13 Schedule) - Updated with Full Audit Fixes & Auto-Environment Loading

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "         PETCARE CRM -- 1-CLICK CLEAN DEPLOYMENT          " -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Cyan

# 0. Tu dong doc cau hinh tu docker-local/.env neu co
$envFile = Join-Path $PSScriptRoot "docker-local\.env"
if (Test-Path $envFile) {
    Write-Host "[0/6] Doc cau hinh tu file $envFile..." -ForegroundColor Gray
    Get-Content $envFile | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
            $parts = $line.Split("=", 2)
            $varName = $parts[0].Trim()
            $varVal = $parts[1].Trim()
            if (-not [System.Environment]::GetEnvironmentVariable($varName)) {
                [System.Environment]::SetEnvironmentVariable($varName, $varVal)
            }
        }
    }
}

$petcareAdminPassword = $env:PETCARE_ADMIN_PASSWORD
if ([string]::IsNullOrWhiteSpace($petcareAdminPassword) -or $petcareAdminPassword.Length -lt 12) {
    Write-Host "PETCARE_ADMIN_PASSWORD chua duoc thiet lap (toi thieu 12 ky tu)." -ForegroundColor Yellow
    $petcareAdminPassword = Read-Host "Vui long nhap mat khau Administrator cho he thong"
    if ([string]::IsNullOrWhiteSpace($petcareAdminPassword) -or $petcareAdminPassword.Length -lt 12) {
        Write-Error "Hay dat PETCARE_ADMIN_PASSWORD (toi thieu 12 ky tu) truoc khi deploy."
        exit 1
    }
    $env:PETCARE_ADMIN_PASSWORD = $petcareAdminPassword
}

function New-SecureSecret32 {
    return [System.Guid]::NewGuid().ToString("N") + [System.Guid]::NewGuid().ToString("N")
}

$petcareOwnerPortalSecret = if ($env:PETCARE_OWNER_PORTAL_SECRET -and $env:PETCARE_OWNER_PORTAL_SECRET.Length -ge 32) { $env:PETCARE_OWNER_PORTAL_SECRET } else { New-SecureSecret32 }
$petcareVietqrSecret = if ($env:PETCARE_VIETQR_WEBHOOK_SECRET -and $env:PETCARE_VIETQR_WEBHOOK_SECRET.Length -ge 32) { $env:PETCARE_VIETQR_WEBHOOK_SECRET } else { New-SecureSecret32 }
$petcareWooSecret = if ($env:PETCARE_WOOCOMMERCE_WEBHOOK_SECRET -and $env:PETCARE_WOOCOMMERCE_WEBHOOK_SECRET.Length -ge 32) { $env:PETCARE_WOOCOMMERCE_WEBHOOK_SECRET } else { New-SecureSecret32 }
$petcareVietqrBankBin = if ($env:PETCARE_VIETQR_BANK_BIN) { $env:PETCARE_VIETQR_BANK_BIN } else { "970436" }
$petcareVietqrAccountNo = if ($env:PETCARE_VIETQR_ACCOUNT_NO) { $env:PETCARE_VIETQR_ACCOUNT_NO } else { "102874628192" }
$petcareVietqrAccountName = if ($env:PETCARE_VIETQR_ACCOUNT_NAME) { $env:PETCARE_VIETQR_ACCOUNT_NAME } else { "PETCARE CLINIC AND SPA" }
$petcareVietqrTemplate = if ($env:PETCARE_VIETQR_TEMPLATE) { $env:PETCARE_VIETQR_TEMPLATE } else { "compact2" }

foreach ($requiredSecret in @($petcareOwnerPortalSecret, $petcareVietqrSecret, $petcareWooSecret)) {
    if ([string]::IsNullOrWhiteSpace($requiredSecret) -or $requiredSecret.Length -lt 32) {
        Write-Error "Hay cau hinh ba webhook/portal secret PETCARE_* (moi secret toi thieu 32 ky tu)."
        exit 1
    }
}
if ($petcareVietqrBankBin -notmatch '^\d{6}$' -or $petcareVietqrAccountNo -notmatch '^\d{6,19}$' -or [string]::IsNullOrWhiteSpace($petcareVietqrAccountName)) {
    Write-Error "Hay cau hinh PETCARE_VIETQR_ACCOUNT_NO (6-19 chu so) va PETCARE_VIETQR_ACCOUNT_NAME; PETCARE_VIETQR_BANK_BIN phai co 6 chu so."
    exit 1
}

# 1. Kiem tra Docker
Write-Host "[1/6] Kiem tra dich vu Docker..." -ForegroundColor White
docker ps > $null 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker Desktop chua khoi dong. Vui long mo Docker Desktop va thu lai!"
    exit 1
}
Write-Host "Docker dang hoat dong on dinh." -ForegroundColor Green

# 2. Xac dinh container va khoi dong
Write-Host "[2/6] Khoi dong cac container PetCare CRM..." -ForegroundColor White
$backendContainer = if (docker ps -a --format '{{.Names}}' | Select-String "^petcare-frappe-local-backend-1$") { "petcare-frappe-local-backend-1" } else { "petcare-backend-1" }
$frontendContainer = if (docker ps -a --format '{{.Names}}' | Select-String "^petcare-frappe-local-frontend-1$") { "petcare-frappe-local-frontend-1" } else { "petcare-frontend-1" }

$isRunning = docker ps --format '{{.Names}}' | Select-String "^$backendContainer$"
if (-not $isRunning) {
    if (Test-Path "docker-local\compose.yaml") {
        Write-Host "Khoi dong stack tu docker-local/compose.yaml..." -ForegroundColor Gray
        docker compose -f docker-local/compose.yaml up -d
        Start-Sleep -Seconds 5
    } else {
        docker start petcare-db-1 petcare-redis-cache-1 petcare-redis-queue-1 petcare-backend-1 petcare-frontend-1 petcare-websocket-1 petcare-queue-short-1 petcare-queue-long-1 petcare-scheduler-1 > $null 2>&1
        Start-Sleep -Seconds 4
    }
}

# Xac dinh ten site
$siteName = "petcare.localhost"
$sitesCheck = docker exec $backendContainer ls sites 2>$null
if ($sitesCheck -match "petcare\.localhost") {
    $siteName = "petcare.localhost"
} elseif ($sitesCheck -match "localhost") {
    $siteName = "localhost"
}

# 3. Dong bo ma nguon giao dien va logic vao container
Write-Host "[3/6] Dong bo ma nguon giao dien va logic vao container ($backendContainer, site: $siteName)..." -ForegroundColor White
if (-not (Test-Path "apps\petcare_crm\petcare_crm\www\frontend.html")) {
    Copy-Item -Path "apps\petcare_crm\petcare_crm\www\index.html" -Destination "apps\petcare_crm\petcare_crm\www\frontend.html" -Force
}
$activeContainers = @($backendContainer)
if (docker ps --format '{{.Names}}' | Select-String "^$frontendContainer$") {
    $activeContainers += $frontendContainer
}

foreach ($c in $activeContainers) {
    docker cp "apps\petcare_crm\petcare_crm\www\index.html" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/www/index.html"
    docker cp "apps\petcare_crm\petcare_crm\www\frontend.html" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/www/frontend.html"
    if (Test-Path "apps\petcare_crm\petcare_crm\www\workspace.html") {
        docker cp "apps\petcare_crm\petcare_crm\www\workspace.html" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/www/workspace.html"
    }
    if (Test-Path "apps\petcare_crm\petcare_crm\www\workspace.py") {
        docker cp "apps\petcare_crm\petcare_crm\www\workspace.py" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/www/workspace.py"
    }
    docker cp "apps\petcare_crm\petcare_crm\api.py" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/api.py"
    docker cp "apps\petcare_crm\petcare_crm\hooks.py" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/hooks.py"
    docker cp "apps\petcare_crm\petcare_crm\modules.txt" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/modules.txt"
    docker cp "apps\petcare_crm\petcare_crm\tasks.py" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/tasks.py"
    docker exec -u root ${c} sh -c "rm -rf /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/tests/*.py /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/tests/__pycache__"
    docker exec -u root ${c} mkdir -p /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/public /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/petcare_crm/workspace /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/petcare_crm/report /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/tests
    docker cp "apps\petcare_crm\petcare_crm\public\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/public/"
    docker cp "apps\petcare_crm\petcare_crm\setup\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/setup/"
    docker cp "apps\petcare_crm\petcare_crm\utils\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/utils/"
    docker cp "apps\petcare_crm\petcare_crm\tests\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/tests/"
    docker cp "apps\petcare_crm\petcare_crm\petcare_crm\doctype\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/petcare_crm/doctype/"
    docker cp "apps\petcare_crm\petcare_crm\petcare_crm\workspace\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/petcare_crm/workspace/"
    docker cp "apps\petcare_crm\petcare_crm\petcare_crm\report\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/petcare_crm/report/"
    docker cp "apps\petcare_crm\petcare_crm\patches\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/patches/"
    docker exec -u root ${c} chmod -R a+rX /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm
    docker exec ${c} ln -sfn /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/public /home/frappe/frappe-bench/assets/petcare_crm
}

if (docker ps --format '{{.Names}}' | Select-String "^$frontendContainer$") {
    $nginxPatchPy = @'
import re
from pathlib import Path
p = Path('/templates/nginx/frappe.conf.template')
text = p.read_text(encoding='utf-8')
def patch_block(src, marker, replacements):
    m = re.search(rf'({re.escape(marker)}\s*\{{.*?\n\t\}})', src, flags=re.S)
    if not m:
        return src
    block = m.group(1)
    for pattern, repl in replacements:
        block = re.sub(pattern, repl, block)
    return src[:m.start(1)] + block + src[m.end(1):]
text = patch_block(text, 'location /socket.io', [
    (r'proxy_set_header X-Frappe-Site-Name .*?;', 'proxy_set_header X-Frappe-Site-Name __SITE_NAME__;'),
    (r'proxy_set_header Origin .*?;', 'proxy_set_header Origin http://frontend:${NGINX_LISTEN_PORT};'),
    (r'proxy_set_header Host .*?;', 'proxy_set_header Host frontend:${NGINX_LISTEN_PORT};'),
])
text = patch_block(text, 'location @webserver', [
    (r'proxy_set_header X-Frappe-Site-Name .*?;', 'proxy_set_header X-Frappe-Site-Name __SITE_NAME__;'),
])
p.write_text(text, encoding='utf-8')
'@.Replace('__SITE_NAME__', $siteName)
    $nginxPatchB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($nginxPatchPy))
    docker exec -u root $frontendContainer python3 -c "import base64; exec(base64.b64decode('$nginxPatchB64').decode('utf-8'))"
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Khong the cap nhat nginx template cho Socket.IO / Site header."
        exit 1
    }
}

$petcareSiteConfigs = @(
    @{ Name = "owner_portal_secret"; Value = $petcareOwnerPortalSecret },
    @{ Name = "vietqr_webhook_secret"; Value = $petcareVietqrSecret },
    @{ Name = "vietqr_bank_bin"; Value = $petcareVietqrBankBin },
    @{ Name = "vietqr_account_no"; Value = $petcareVietqrAccountNo },
    @{ Name = "vietqr_account_name"; Value = $petcareVietqrAccountName },
    @{ Name = "vietqr_template"; Value = $petcareVietqrTemplate },
    @{ Name = "woocommerce_webhook_secret"; Value = $petcareWooSecret }
)
foreach ($siteConfig in $petcareSiteConfigs) {
    docker exec $backendContainer bench --site $siteName set-config $siteConfig.Name $siteConfig.Value
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Khong the ghi site config bat buoc: $($siteConfig.Name)."
        exit 1
    }
}
docker exec $backendContainer bench --site $siteName migrate
if ($LASTEXITCODE -ne 0) {
    Write-Error "Frappe migrate that bai. Dung deploy de tranh schema va code khong dong bo."
    exit 1
}
docker exec $backendContainer bench clear-cache
docker exec $backendContainer bench clear-website-cache
docker restart $backendContainer
if (docker ps --format '{{.Names}}' | Select-String "^$frontendContainer$") {
    docker restart $frontendContainer
}
Start-Sleep -Seconds 4
foreach ($c in $activeContainers) {
    docker exec ${c} ln -sfn /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/public /home/frappe/frappe-bench/assets/petcare_crm
}
docker exec $backendContainer bench --site $siteName set-admin-password $petcareAdminPassword
if ($LASTEXITCODE -ne 0) {
    Write-Error "Khong the cap nhat mat khau Administrator. Dung deploy de tranh dung credential mac dinh."
    exit 1
}

# 4. Nap du lieu mau thuan Viet da dang va tinh toan khuyen nghi
Write-Host "[4/6] Nap du lieu mau thuan Viet va tinh toan khuyen nghi..." -ForegroundColor White
docker exec $backendContainer bench --site $siteName execute petcare_crm.patches.v1_0.seed_demo_data.execute
docker exec $backendContainer bench --site $siteName execute petcare_crm.tasks.daily_petcare_scan

# 5. Chay kiem thu tu dong tren Frappe runtime (full app live suite)
Write-Host "[5/6] Chay kiem thu tu dong tren Frappe runtime..." -ForegroundColor White
docker exec -w /home/frappe/frappe-bench/sites $backendContainer bench --site $siteName run-tests --app petcare_crm
if ($LASTEXITCODE -ne 0) {
    Write-Error "Frappe runtime tests that bai. Khong danh dau deploy thanh cong."
    exit 1
}

# 6. Thong bao hoan tat
Write-Host ""
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "             HE THONG DA SAN SANG HOAT DONG               " -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "Giao dien le tan va tra cuu:  http://localhost:8088/frontend" -ForegroundColor Yellow
Write-Host "Trang chu he thong:          http://localhost:8088/" -ForegroundColor Yellow
Write-Host "Cong quan tri Frappe Desk:   http://localhost:8088/app" -ForegroundColor Yellow
Write-Host "Tai khoan: Administrator | Mat khau: da duoc cap nhat theo cau hinh" -ForegroundColor Gray
Write-Host "==========================================================" -ForegroundColor Green
