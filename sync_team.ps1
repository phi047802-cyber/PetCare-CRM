<#
.SYNOPSIS
  Đồng bộ code mới nhất sau khi git pull vào toàn bộ Docker stack (Frappe + WordPress/WooCommerce).
  Hỗ trợ cả stack Frappe v16 (petcare-backend-1 / petcare-frontend-1) và stack docker-local (petcare-frappe-local-*).
#>

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "   PETCARE CRM -- DONG BO CODE & GIAO DIEN SAU GIT PULL   " -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Kiểm tra Docker
docker info --format "{{.ServerVersion}}" > $null 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker Desktop chua chay. Vui long mo Docker Desktop va thu lai."
    exit 1
}

# 2. Nhận diện stack Frappe đang dùng
$allNames = docker ps -a --format "{{.Names}}"
$isLocalStack = [bool]($allNames | Select-String "^petcare-frappe-local-backend-1$")
$isV16Stack = [bool]($allNames | Select-String "^petcare-backend-1$")

if ($isV16Stack) {
    $backend = "petcare-backend-1"
    $frontend = "petcare-frontend-1"
    $containers = @("petcare-backend-1", "petcare-frontend-1", "petcare-queue-short-1", "petcare-queue-long-1", "petcare-scheduler-1")
    $crmInternalUrl = "http://petcare-frontend-1:8080"
    $sharedNetwork = "petcare_default"
} elseif ($isLocalStack) {
    $backend = "petcare-frappe-local-backend-1"
    $frontend = "petcare-frappe-local-frontend-1"
    $containers = @("petcare-frappe-local-backend-1", "petcare-frappe-local-frontend-1", "petcare-frappe-local-queue-1", "petcare-frappe-local-scheduler-1")
    $crmInternalUrl = "http://frontend:8080"
    $sharedNetwork = "petcare-frappe-local_default"
} else {
    Write-Host "[!] Chua tim thay container Frappe. Dang khoi dong tu docker-local/compose.yaml..." -ForegroundColor Yellow
    if (-not (Test-Path "docker-local\.env")) {
        Write-Host "[*] Tu dong tao docker-local\.env voi mat khau ngau nhien cho may local..." -ForegroundColor Yellow
        $randDb = [guid]::NewGuid().ToString("N").Substring(0, 16)
        $randAdm = "PetCare@" + [guid]::NewGuid().ToString("N").Substring(0, 10)
        $randWpDb = [guid]::NewGuid().ToString("N").Substring(0, 16)
        $randWpRoot = [guid]::NewGuid().ToString("N").Substring(0, 16)
        $randWpAdm = "WpCare@" + [guid]::NewGuid().ToString("N").Substring(0, 10)
        @(
            "PETCARE_CRM_PORT=8080"
            "PETCARE_N8N_PORT=5678"
            "PETCARE_WP_PORT=8090"
            "PETCARE_DB_PASSWORD=$randDb"
            "PETCARE_ADMIN_PASSWORD=$randAdm"
            "PETCARE_WP_DB_PASSWORD=$randWpDb"
            "PETCARE_WP_DB_ROOT_PASSWORD=$randWpRoot"
            "PETCARE_WP_ADMIN_USER=petcare_admin"
            "PETCARE_WP_ADMIN_PASSWORD=$randWpAdm"
        ) | Set-Content -Path "docker-local\.env" -Encoding UTF8
        Write-Host "    => Da tao docker-local\.env! Admin CRM Pass: $randAdm | WP Admin Pass: $randWpAdm" -ForegroundColor Green
    }
    docker compose -f docker-local/compose.yaml up -d --build
    $backend = "petcare-frappe-local-backend-1"
    $frontend = "petcare-frappe-local-frontend-1"
    $containers = @("petcare-frappe-local-backend-1", "petcare-frappe-local-frontend-1", "petcare-frappe-local-queue-1", "petcare-frappe-local-scheduler-1")
    $crmInternalUrl = "http://frontend:8080"
    $sharedNetwork = "petcare-frappe-local_default"
}

# Đảm bảo các container Frappe đang chạy
$running = docker ps --format "{{.Names}}"
foreach ($c in $containers) {
    if (($allNames | Select-String "^$c$") -and -not ($running | Select-String "^$c$")) {
        docker start $c | Out-Null
    }
}

# 3. Kiểm tra phiên bản Frappe đang chạy
Write-Host "`n[1/4] Phien ban Frappe/App trong container ($backend):" -ForegroundColor White
docker exec $backend bench version

# Xác định tên site
$siteName = "petcare.localhost"
$sitesList = docker exec $backend ls sites 2>$null
if ($sitesList -match "petcare\.localhost") {
    $siteName = "petcare.localhost"
} elseif ($sitesList -match "localhost") {
    $siteName = "localhost"
}

# 4. Đồng bộ mã nguồn petcare_crm vào tất cả container Frappe
Write-Host "`n[2/4] Dang dong bo ma nguon giao dien & API vao Frappe ($siteName)..." -ForegroundColor White
foreach ($c in $containers) {
    if (-not ($allNames | Select-String "^$c$")) { continue }
    docker cp "apps\petcare_crm\petcare_crm\api.py" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/api.py"
    docker cp "apps\petcare_crm\petcare_crm\hooks.py" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/hooks.py"
    docker cp "apps\petcare_crm\petcare_crm\modules.txt" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/modules.txt"
    docker cp "apps\petcare_crm\petcare_crm\tasks.py" "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/tasks.py"
    docker cp "apps\petcare_crm\petcare_crm\www\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/www/"
    docker exec -u root $c rm -f /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/www/wordpress-lead-demo.html
    docker cp "apps\petcare_crm\petcare_crm\public\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/public/"
    docker cp "apps\petcare_crm\petcare_crm\setup\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/setup/"
    docker cp "apps\petcare_crm\petcare_crm\utils\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/utils/"
    docker cp "apps\petcare_crm\petcare_crm\n8n_templates\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/n8n_templates/"
    docker cp "apps\petcare_crm\petcare_crm\petcare_crm\." "${c}:/home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/petcare_crm/"
    docker exec -u root $c chmod -R a+rX /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm
    docker exec $c ln -sfn /home/frappe/frappe-bench/apps/petcare_crm/petcare_crm/public /home/frappe/frappe-bench/assets/petcare_crm
}

Write-Host "`n[3/4] Dang chay bench migrate & xoa cache Frappe..." -ForegroundColor White
docker exec $backend bench --site $siteName migrate
if ($LASTEXITCODE -ne 0) {
    Write-Error "bench migrate that bai!"
    exit 1
}
docker exec $backend bench --site $siteName clear-cache
docker exec $backend bench --site $siteName clear-website-cache

foreach ($c in $containers) {
    if ($allNames | Select-String "^$c$") {
        docker restart $c | Out-Null
    }
}

# 5. Đồng bộ WordPress + WooCommerce Storefront
Write-Host "`n[4/4] Dang dong bo WordPress & WooCommerce Storefront (http://localhost:8090)..." -ForegroundColor White
if (-not (Test-Path "docker-local\.env")) {
    Write-Warning "Chua co docker-local/.env nen bo qua buoc dong bo WordPress. Hay tao tu docker-local/.env.example."
} else {
    docker compose -f docker-local/compose.yaml up -d --no-deps wp-db wordpress
    if ($sharedNetwork -eq "petcare_default") {
        $wpNets = docker inspect -f "{{json .NetworkSettings.Networks}}" petcare-frappe-local-wordpress-1
        if ($wpNets -notmatch '"petcare_default"') {
            docker network connect petcare_default petcare-frappe-local-wordpress-1
        }
    }
    docker compose -f docker-local/compose.yaml run --rm --no-deps -e PETCARE_CRM_INTERNAL_URL=$crmInternalUrl wp-setup
}

Write-Host "`n==========================================================" -ForegroundColor Green
Write-Host "               DONG BO HOAN TAT 100%!                     " -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "Quan trong: Mo trinh duyet, bam F12 -> Console va chay:" -ForegroundColor Yellow
Write-Host "  localStorage.clear(); location.reload();" -ForegroundColor Cyan
Write-Host "Sau do kiem tra:" -ForegroundColor White
Write-Host "  - PetCare CRM Portal : http://localhost:8080/"
Write-Host "  - Frappe Desk        : http://localhost:8080/desk/petcare-crm  (v16) hoac /app/petcare-crm (v15)"
Write-Host "  - WordPress & Shop   : http://localhost:8090/"
Write-Host "  - n8n Automation     : http://localhost:5678/"
