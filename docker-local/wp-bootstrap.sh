#!/bin/sh
set -e

export WP_CLI_PHP_ARGS="-d memory_limit=512M"
WP_PATH="/var/www/html"
WP_URL="http://localhost:${PETCARE_WP_PORT:-8090}"
WP_ADMIN="${PETCARE_WP_ADMIN_USER:-petcare_admin}"
WP_PASS="${PETCARE_WP_ADMIN_PASSWORD}"

echo "[wp-setup] Waiting for WordPress core files and database..."
i=0
until [ -f "$WP_PATH/wp-includes/version.php" ]; do
  i=$((i + 1))
  if [ "$i" -gt 60 ]; then
    echo "[wp-setup] Timed out waiting for WordPress files."
    exit 1
  fi
  sleep 2
done

# Ensure wp-config.php exists
if [ ! -f "$WP_PATH/wp-config.php" ] && [ -f "$WP_PATH/wp-config-sample.php" ]; then
  wp config create \
    --path="$WP_PATH" \
    --dbname="${WORDPRESS_DB_NAME:-wordpress}" \
    --dbuser="${WORDPRESS_DB_USER:-wordpress}" \
    --dbpass="${WORDPRESS_DB_PASSWORD}" \
    --dbhost="${WORDPRESS_DB_HOST:-wp-db}" \
    --skip-check \
    --allow-root || true
fi

until wp db check --path="$WP_PATH" --allow-root >/dev/null 2>&1; do
  sleep 2
done

wp config set WP_MEMORY_LIMIT '512M' --path="$WP_PATH" --allow-root >/dev/null 2>&1 || true

if ! wp core is-installed --path="$WP_PATH" --allow-root >/dev/null 2>&1; then
  echo "[wp-setup] Installing WordPress at $WP_URL..."
  wp core install \
    --path="$WP_PATH" \
    --url="$WP_URL" \
    --title="PetCare Spa & Clinic Store" \
    --admin_user="$WP_ADMIN" \
    --admin_password="$WP_PASS" \
    --admin_email="wp-admin@example.com" \
    --skip-email \
    --allow-root
fi

wp option update home "$WP_URL" --path="$WP_PATH" --allow-root
wp option update siteurl "$WP_URL" --path="$WP_PATH" --allow-root
wp option update timezone_string "Asia/Ho_Chi_Minh" --path="$WP_PATH" --allow-root
wp rewrite structure '/%postname%/' --path="$WP_PATH" --allow-root || true
wp rewrite flush --hard --path="$WP_PATH" --allow-root || true

echo "[wp-setup] Installing WooCommerce & Storefront..."
mkdir -p "$WP_PATH/wp-content/mu-plugins"
cat > "$WP_PATH/wp-content/mu-plugins/petcare-install-timeout.php" <<'EOF'
<?php
add_filter('http_request_timeout', function() { return 300; });
EOF

if ! wp plugin is-installed woocommerce --path="$WP_PATH" --allow-root >/dev/null 2>&1; then
  wp plugin install woocommerce --activate --path="$WP_PATH" --allow-root
else
  wp plugin activate woocommerce --path="$WP_PATH" --allow-root || true
fi

if ! wp plugin is-installed contact-form-7 --path="$WP_PATH" --allow-root >/dev/null 2>&1; then
  wp plugin install contact-form-7 --activate --path="$WP_PATH" --allow-root || true
else
  wp plugin activate contact-form-7 --path="$WP_PATH" --allow-root || true
fi

if ! wp theme is-installed storefront --path="$WP_PATH" --allow-root >/dev/null 2>&1; then
  wp theme install storefront --activate --path="$WP_PATH" --allow-root || true
else
  wp theme activate storefront --path="$WP_PATH" --allow-root || true
fi
rm -f "$WP_PATH/wp-content/mu-plugins/petcare-install-timeout.php"

wp plugin activate petcare-lead-capture --path="$WP_PATH" --allow-root || true

# Default CRM connector settings (can be changed on WP Admin -> PetCare CRM UI)
CRM_INTERNAL_URL="${PETCARE_CRM_INTERNAL_URL:-http://frontend:8080}"
if [ -z "$(wp option get petcare_crm_url --path="$WP_PATH" --allow-root 2>/dev/null || true)" ]; then
  wp option update petcare_crm_url "$CRM_INTERNAL_URL" --path="$WP_PATH" --allow-root
fi
wp option update petcare_wc_sync_enabled 1 --path="$WP_PATH" --allow-root
wp option update petcare_lead_source "Website WordPress" --path="$WP_PATH" --allow-root

# WooCommerce base options (VND, COD + BACS enabled for instant UI checkout)
wp option update woocommerce_currency "VND" --path="$WP_PATH" --allow-root
wp option update woocommerce_default_country "VN" --path="$WP_PATH" --allow-root
wp option update woocommerce_price_num_decimals "0" --path="$WP_PATH" --allow-root
wp option update woocommerce_price_thousand_sep "." --path="$WP_PATH" --allow-root
wp option update woocommerce_coming_soon "no" --path="$WP_PATH" --allow-root
wp option update woocommerce_store_pages_only "no" --path="$WP_PATH" --allow-root
wp option update woocommerce_onboarding_profile '{"skipped":true}' --format=json --path="$WP_PATH" --allow-root || true

cat > /tmp/petcare-seed.php <<'PHPEOF'
<?php
if (function_exists("WC")) {
    update_option("woocommerce_cod_settings", ["enabled" => "yes", "title" => "Thanh toán tại quầy / COD", "description" => "Thanh toán trực tiếp tại PetCare Spa & Clinic hoặc khi nhận dịch vụ."]);
    update_option("woocommerce_bacs_settings", ["enabled" => "yes", "title" => "Chuyển khoản ngân hàng (VietQR)", "description" => "Chuyển khoản theo hướng dẫn xác nhận đơn hàng."]);
}

function petcare_ensure_page($slug, $title, $content) {
    $existing = get_page_by_path($slug);
    if ($existing) {
        wp_update_post(["ID" => $existing->ID, "post_title" => $title, "post_content" => $content, "post_status" => "publish"]);
        return $existing->ID;
    }
    return wp_insert_post([
        "post_type" => "page",
        "post_status" => "publish",
        "post_name" => $slug,
        "post_title" => $title,
        "post_content" => $content,
    ]);
}

$home_content = '
<div class="petcare-home-hero">
  <div>
    <div class="petcare-hero-pill">🐾 PetCare Care Intelligence • Spa &amp; Clinic</div>
    <h2>Chăm Sóc Thú Cưng Chuẩn Y Khoa &amp; Spa Cao Cấp</h2>
    <p>Trải nghiệm dịch vụ tắm thảo dược, cắt tỉa tạo kiểu, khám sức khỏe định kỳ và lưu trú cho bé cưng — mọi lịch hẹn &amp; đơn hàng tự động đồng bộ về PetCare CRM.</p>
    <div class="petcare-hero-actions">
      <a class="petcare-btn-primary" href="/shop/">🛍️ Xem Cửa Hàng Dịch Vụ</a>
      <a class="petcare-btn-secondary" href="/dat-lich-tu-van/">📅 Đặt Lịch Tư Vấn Ngay</a>
    </div>
  </div>
  <div class="petcare-hero-stats">
    <div class="petcare-stat-box"><strong>16+ Dịch vụ</strong><span>Đồng bộ giá niêm yết theo SKU từ PetCare CRM</span></div>
    <div class="petcare-stat-box"><strong>15 Phút</strong><span>Tư vấn viên liên hệ xác nhận lịch ngay sau khi đặt</span></div>
    <div class="petcare-stat-box"><strong>VIP &amp; Ví</strong><span>Tự động áp dụng quyền lợi thẻ hội viên</span></div>
    <div class="petcare-stat-box"><strong>100% Bảo mật</strong><span>Xác thực Token &amp; chữ ký HMAC-SHA256</span></div>
  </div>
</div>

<div class="petcare-section-heading">
  <h3>✨ Dịch Vụ Nổi Bật</h3>
  <a href="/shop/">Xem tất cả dịch vụ →</a>
</div>
[products limit="4" columns="4"]

<div class="petcare-section-heading" style="margin-top:2.5rem;">
  <h3>📅 Đăng Ký Tư Vấn &amp; Đặt Lịch Nhanh</h3>
  <a href="/dat-lich-tu-van/">Mở trang riêng →</a>
</div>
[petcare_lead_form]
';

$home_id = petcare_ensure_page(
    "trang-chu",
    "PetCare Spa & Clinic",
    $home_content
);
update_post_meta($home_id, "_wp_page_template", "template-fullwidth.php");
update_option("show_on_front", "page");
update_option("page_on_front", $home_id);

$lead_page_id = petcare_ensure_page(
    "dat-lich-tu-van",
    "Đặt Lịch & Tư Vấn Thú Cưng",
    "[petcare_lead_form]"
);
update_post_meta($lead_page_id, "_wp_page_template", "template-fullwidth.php");

// Seed Contact Form 7 form & dedicated CF7 page if Contact Form 7 is active
$cf7_page_id = 0;
if (class_exists("WPCF7_ContactForm")) {
    $cf7_title = "Đặt Lịch Tư Vấn PetCare (CF7)";
    $existing_cf7 = get_posts([
        "post_type"   => "wpcf7_contact_form",
        "title"       => $cf7_title,
        "numberposts" => 1,
        "post_status" => "any",
    ]);
    $cf7_form_markup = "<label>Họ và tên khách hàng (*)\n[text* your-name placeholder \"VD: Nguyễn Văn An\"]</label>\n\n"
        . "<label>Số điện thoại (*)\n[tel* your-phone placeholder \"VD: 0912345678\"]</label>\n\n"
        . "<label>Email liên hệ\n[email your-email placeholder \"VD: an.nguyen@example.com\"]</label>\n\n"
        . "<label>Dịch vụ quan tâm\n[select your-service \"Grooming Toàn Diện\" \"Spa & Tắm Thảo Dược\" \"Tiêm Phòng 7 Bệnh & Dại\" \"Khám Sức Khỏe Tổng Quát\"]</label>\n\n"
        . "<label>Thông tin bé cưng & Ghi chú\n[textarea your-message placeholder \"Tên bé cưng, giống, cân nặng, thời gian mong muốn...\"]</label>\n\n"
        . "[submit \"Gửi Đăng Ký Qua Contact Form 7\"]";

    if (!empty($existing_cf7)) {
        $cf7_id = (int)$existing_cf7[0]->ID;
    } else {
        $cf7_post = WPCF7_ContactForm::get_template(["title" => $cf7_title]);
        $cf7_post->set_properties([
            "form"                => $cf7_form_markup,
            "additional_settings" => "skip_mail: on",
        ]);
        $cf7_id = (int)$cf7_post->save();
    }
    if ($cf7_id > 0) {
        update_post_meta($cf7_id, "_additional_settings", "skip_mail: on");
        $cf7_shortcode = "[contact-form-7 id=\"{$cf7_id}\" title=\"{$cf7_title}\"]";
        $cf7_page_id = petcare_ensure_page(
            "dat-lich-cf7",
            "Đặt Lịch Tư Vấn (Contact Form 7)",
            "<p>Biểu mẫu sử dụng plugin <strong>Contact Form 7</strong> tích hợp trực tiếp với <strong>PetCare CRM</strong> qua hook <code>wpcf7_mail_sent</code> &amp; bảng ánh xạ trường dữ liệu trên giao diện.</p>" . $cf7_shortcode
        );
        update_post_meta($cf7_page_id, "_wp_page_template", "template-fullwidth.php");
    }
}

$shop_page = get_page_by_path("shop");
if (!$shop_page) {
    $shop_id = petcare_ensure_page("shop", "Cửa Hàng Dịch Vụ PetCare", "");
} else {
    $shop_id = $shop_page->ID;
}
update_option("woocommerce_shop_page_id", $shop_id);

$cart_id = petcare_ensure_page("cart", "Giỏ Hàng", "[woocommerce_cart]");
update_option("woocommerce_cart_page_id", $cart_id);

$checkout_id = petcare_ensure_page("checkout", "Thanh Toán Dịch Vụ", "[woocommerce_checkout]");
update_option("woocommerce_checkout_page_id", $checkout_id);

// Seed default WooCommerce products matching PetCare Service SKUs if missing
if (class_exists("WC_Product_Simple")) {
    $catalog = [
        ["sku" => "SRV-GROOM", "name" => "Grooming Toàn Diện", "price" => "350000", "desc" => "Tắm sấy, cắt tỉa tạo kiểu, vệ sinh tai và cắt móng chuyên sâu."],
        ["sku" => "SRV-SPA", "name" => "Spa & Tắm Thảo Dược", "price" => "450000", "desc" => "Tắm tinh dầu thảo dược dưỡng lông và thư giãn cho thú cưng."],
        ["sku" => "SRV-VACCINE", "name" => "Tiêm Phòng 7 Bệnh & Dại", "price" => "280000", "desc" => "Tiêm vắc-xin phòng bệnh định kỳ kèm theo dõi sau tiêm bởi bác sĩ thú y."],
        ["sku" => "SRV-CHECKUP", "name" => "Khám Sức Khỏe Tổng Quát", "price" => "200000", "desc" => "Khám lâm sàng toàn diện, kiểm tra cân nặng, tim phổi và da lông."],
    ];
    foreach ($catalog as $item) {
        if (!wc_get_product_id_by_sku($item["sku"])) {
            $p = new WC_Product_Simple();
            $p->set_sku($item["sku"]);
            $p->set_name($item["name"]);
            $p->set_regular_price($item["price"]);
            $p->set_price($item["price"]);
            $p->set_description($item["desc"]);
            $p->set_short_description($item["desc"]);
            $p->set_status("publish");
            $p->set_catalog_visibility("visible");
            $p->set_virtual(true);
            $p->save();
        }
    }
}

// Primary navigation menu
$menu_name = "PetCare Main Menu";
$menu_obj = wp_get_nav_menu_object($menu_name);
if (!$menu_obj) {
    $menu_id = wp_create_nav_menu($menu_name);
    if (!is_wp_error($menu_id)) {
        wp_update_nav_menu_item($menu_id, 0, ["menu-item-title" => "Trang chủ", "menu-item-object-id" => $home_id, "menu-item-object" => "page", "menu-item-type" => "post_type", "menu-item-status" => "publish"]);
        wp_update_nav_menu_item($menu_id, 0, ["menu-item-title" => "Cửa hàng Dịch vụ", "menu-item-object-id" => $shop_id, "menu-item-object" => "page", "menu-item-type" => "post_type", "menu-item-status" => "publish"]);
        wp_update_nav_menu_item($menu_id, 0, ["menu-item-title" => "Đặt lịch Tư vấn", "menu-item-object-id" => $lead_page_id, "menu-item-object" => "page", "menu-item-type" => "post_type", "menu-item-status" => "publish"]);
        if (!empty($cf7_page_id)) {
            wp_update_nav_menu_item($menu_id, 0, ["menu-item-title" => "Form Contact Form 7", "menu-item-object-id" => $cf7_page_id, "menu-item-object" => "page", "menu-item-type" => "post_type", "menu-item-status" => "publish"]);
        }
        wp_update_nav_menu_item($menu_id, 0, ["menu-item-title" => "Giỏ hàng", "menu-item-object-id" => $cart_id, "menu-item-object" => "page", "menu-item-type" => "post_type", "menu-item-status" => "publish"]);
        wp_update_nav_menu_item($menu_id, 0, ["menu-item-title" => "Thanh toán", "menu-item-object-id" => $checkout_id, "menu-item-object" => "page", "menu-item-type" => "post_type", "menu-item-status" => "publish"]);
        $locs = get_theme_mod("nav_menu_locations", []);
        $locs["primary"] = $menu_id;
        $locs["handheld"] = $menu_id;
        set_theme_mod("nav_menu_locations", $locs);
    }
} elseif (!empty($cf7_page_id)) {
    $items = wp_get_nav_menu_items($menu_obj->term_id) ?: [];
    $has_cf7 = false;
    foreach ($items as $it) {
        if ((int)$it->object_id === (int)$cf7_page_id) {
            $has_cf7 = true;
            break;
        }
    }
    if (!$has_cf7) {
        wp_update_nav_menu_item($menu_obj->term_id, 0, ["menu-item-title" => "Form Contact Form 7", "menu-item-object-id" => $cf7_page_id, "menu-item-object" => "page", "menu-item-type" => "post_type", "menu-item-status" => "publish"]);
    }
}

// Attach studio product images to any WooCommerce products missing a thumbnail
if (class_exists("PetCare_Lead_Capture") && function_exists("wc_get_products")) {
    $pc = PetCare_Lead_Capture::get_instance();
    $media_map = $pc->ensure_service_media_map();
    foreach (wc_get_products(["limit" => 100]) as $prod) {
        if (!$prod->get_image_id()) {
            $cats = wp_get_post_terms($prod->get_id(), "product_cat", ["fields" => "names"]);
            $cat_str = is_array($cats) ? implode(" ", $cats) : "";
            $img_id = $pc->pick_service_image_id($media_map, $prod->get_sku(), $prod->get_name(), $cat_str);
            if ($img_id) {
                $prod->set_image_id($img_id);
                $prod->save();
            }
        }
    }
}
PHPEOF
wp eval-file /tmp/petcare-seed.php --path="$WP_PATH" --allow-root
rm -f /tmp/petcare-seed.php

wp cache flush --path="$WP_PATH" --allow-root >/dev/null 2>&1 || true

chown -R www-data:www-data "$WP_PATH/wp-content" 2>/dev/null || true
echo "[wp-setup] Done! WordPress + WooCommerce + PetCare Connector ready at $WP_URL"
