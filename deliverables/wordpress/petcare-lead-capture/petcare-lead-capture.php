<?php
/**
 * Plugin Name: PetCare CRM Connector (Lead & WooCommerce)
 * Plugin URI:  https://github.com/petcare-crm
 * Description: Kết nối WordPress & WooCommerce với Frappe PetCare CRM: Form đặt lịch [petcare_lead_form], đồng bộ Danh mục Dịch vụ (SKU), Checkout Thú cưng, Webhook Đơn hàng HMAC-SHA256 và Nhật ký đồng bộ ngay trên WP Admin.
 * Version:     2.0.0
 * Author:      PetCare CRM Development Team
 * License:     GPL-2.0+
 * Text Domain: petcare-lead-capture
 */

if (!defined('ABSPATH')) {
    exit;
}

define('PETCARE_LEAD_VERSION', '2.0.1');
define('PETCARE_LEAD_PLUGIN_DIR', plugin_dir_path(__FILE__));
define('PETCARE_LEAD_PLUGIN_URL', plugin_dir_url(__FILE__));

class PetCare_Lead_Capture {

    private static $instance = null;

    public static function get_instance() {
        if (self::$instance === null) {
            self::$instance = new self();
        }
        return self::$instance;
    }

    private function __construct() {
        add_shortcode('petcare_lead_form', [$this, 'render_lead_form']);
        add_action('wp_enqueue_scripts', [$this, 'register_assets'], 999);
        add_action('rest_api_init', [$this, 'register_rest_routes']);
        add_action('wpcf7_mail_sent', [$this, 'handle_cf7_submission']);

        if (is_admin()) {
            add_action('admin_menu', [$this, 'add_admin_menu']);
            add_action('admin_init', [$this, 'register_settings']);
            add_action('wp_ajax_petcare_test_connection', [$this, 'ajax_test_connection']);
            add_action('wp_ajax_petcare_sync_services_to_woo', [$this, 'ajax_sync_services_to_woo']);
            add_action('wp_ajax_petcare_clear_sync_logs', [$this, 'ajax_clear_sync_logs']);
        }

        require_once PETCARE_LEAD_PLUGIN_DIR . 'includes/class-petcare-woocommerce-sync.php';
        new PetCare_WooCommerce_Sync();
    }

    public static function get_crm_config() {
        $crm_url = defined('PETCARE_CRM_URL')
            ? PETCARE_CRM_URL
            : get_option('petcare_crm_url', 'http://frontend:8080');
        $api_key = defined('PETCARE_API_KEY')
            ? PETCARE_API_KEY
            : get_option('petcare_api_key', '');
        $api_secret = defined('PETCARE_API_SECRET')
            ? PETCARE_API_SECRET
            : get_option('petcare_api_secret', '');
        $wc_secret = defined('PETCARE_WC_WEBHOOK_SECRET')
            ? PETCARE_WC_WEBHOOK_SECRET
            : get_option('petcare_wc_webhook_secret', '');
        $source = get_option('petcare_lead_source', 'Website WordPress');

        return [
            'crm_url'    => rtrim((string)$crm_url, '/'),
            'api_key'    => trim((string)$api_key),
            'api_secret' => trim((string)$api_secret),
            'wc_secret'  => trim((string)$wc_secret),
            'wc_enabled' => (bool)get_option('petcare_wc_sync_enabled', 1),
            'source'     => trim((string)$source) ?: 'Website WordPress',
        ];
    }

    public static function should_verify_ssl($url) {
        $host = wp_parse_url((string)$url, PHP_URL_HOST);
        $scheme = wp_parse_url((string)$url, PHP_URL_SCHEME);
        if ($scheme !== 'https') {
            return false;
        }
        $local_hosts = ['127.0.0.1', 'localhost', 'host.docker.internal', 'frontend', 'petcare-frappe-local-frontend-1'];
        return !in_array(strtolower((string)$host), $local_hosts, true);
    }

    public static function log_sync_event($channel, $reference, $status, $http_code, $crm_id, $message) {
        $logs = get_option('petcare_crm_sync_logs', []);
        if (!is_array($logs)) {
            $logs = [];
        }
        array_unshift($logs, [
            'time'      => current_time('Y-m-d H:i:s'),
            'channel'   => sanitize_text_field((string)$channel),
            'reference' => sanitize_text_field((string)$reference),
            'status'    => sanitize_text_field((string)$status),
            'http_code' => (int)$http_code,
            'crm_id'    => sanitize_text_field((string)$crm_id),
            'message'   => sanitize_text_field(mb_substr((string)$message, 0, 220)),
        ]);
        if (count($logs) > 50) {
            $logs = array_slice($logs, 0, 50);
        }
        update_option('petcare_crm_sync_logs', $logs, false);
    }

    private function fetch_crm_services() {
        $cached = get_transient('petcare_crm_services_cache');
        if (is_array($cached) && !empty($cached)) {
            return $cached;
        }

        $cfg = self::get_crm_config();
        if (empty($cfg['crm_url']) || empty($cfg['api_key']) || empty($cfg['api_secret'])) {
            return [];
        }

        $resp = wp_remote_post($cfg['crm_url'] . '/api/method/petcare_crm.api.get_service_catalog', [
            'headers' => [
                'Content-Type'  => 'application/json',
                'Accept'        => 'application/json',
                'Authorization' => 'token ' . $cfg['api_key'] . ':' . $cfg['api_secret'],
            ],
            'body'      => '{}',
            'timeout'   => 10,
            'sslverify' => self::should_verify_ssl($cfg['crm_url']),
        ]);

        if (is_wp_error($resp) || wp_remote_retrieve_response_code($resp) !== 200) {
            return [];
        }

        $data = json_decode(wp_remote_retrieve_body($resp), true);
        $list = $data['message'] ?? [];
        if (is_array($list) && !empty($list)) {
            set_transient('petcare_crm_services_cache', $list, 300);
            return $list;
        }
        return [];
    }

    public function register_assets() {
        wp_enqueue_style(
            'petcare-storefront-style',
            PETCARE_LEAD_PLUGIN_URL . 'assets/css/petcare-storefront.css',
            [],
            PETCARE_LEAD_VERSION
        );

        wp_register_style(
            'petcare-form-style',
            PETCARE_LEAD_PLUGIN_URL . 'assets/css/petcare-form.css',
            [],
            PETCARE_LEAD_VERSION
        );

        wp_register_script(
            'petcare-form-script',
            PETCARE_LEAD_PLUGIN_URL . 'assets/js/petcare-form.js',
            [],
            PETCARE_LEAD_VERSION,
            true
        );
    }

    public function render_lead_form($atts) {
        wp_enqueue_style('petcare-form-style');
        wp_enqueue_script('petcare-form-script');

        $form_config = [
            'rest_url' => esc_url_raw(rest_url('petcare/v1/lead')),
            'nonce'    => wp_create_nonce('wp_rest'),
        ];
        wp_localize_script('petcare-form-script', 'PetCareConfig', $form_config);

        $atts = shortcode_atts([
            'title'       => 'ĐẶT LỊCH HẸN & TƯ VẤN CHĂM SÓC THÚ CƯNG',
            'subtitle'    => 'Để lại thông tin để nhận tư vấn chuyên môn và ưu đãi dịch vụ từ đội ngũ Bác sĩ & Chuyên viên PetCare.',
            'button_text' => 'Gửi Thông Tin Đặt Lịch Ngay',
        ], $atts, 'petcare_lead_form');

        $crm_services = $this->fetch_crm_services();

        ob_start();
        echo '<script>window.PetCareConfig = ' . wp_json_encode($form_config, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) . ';</script>';
        ?>
        <div class="petcare-lead-container" id="petcare-lead-wrapper">
            <aside class="petcare-brand-aside">
                <div>
                    <div class="petcare-aside-badge">🐾 PetCare Spa &amp; Clinic</div>
                    <h2 class="petcare-aside-heading">Chăm Sóc Toàn Diện Cho Người Bạn Bốn Chân</h2>
                    <p class="petcare-aside-desc">Đặt lịch tư vấn trực tuyến nhanh chóng. Hồ sơ bé cưng và quyền lợi hội viên được đồng bộ tức thì với PetCare CRM.</p>
                    <ul class="petcare-aside-points">
                        <li><span class="petcare-point-dot">✓</span><span>Đội ngũ Bác sĩ Thú y &amp; Groomer giàu kinh nghiệm</span></li>
                        <li><span class="petcare-point-dot">✓</span><span>Xác nhận lịch hẹn &amp; tư vấn viên phản hồi trong 15 phút</span></li>
                        <li><span class="petcare-point-dot">✓</span><span>Tự động áp dụng ưu đãi Thẻ Hội Viên &amp; nhắc lịch định kỳ</span></li>
                    </ul>
                </div>
                <div class="petcare-aside-footer">
                    <div>Hotline hỗ trợ: <strong>1900-6868</strong></div>
                    <div>Giờ mở cửa: 08:00 – 20:00 (Thứ 2 – Chủ Nhật)</div>
                </div>
            </aside>

            <div class="petcare-form-main">
                <div class="petcare-lead-header">
                    <div class="petcare-lead-badge">🐾 PetCare Care Intelligence</div>
                    <h3 class="petcare-lead-title"><?php echo esc_html($atts['title']); ?></h3>
                    <p class="petcare-lead-subtitle"><?php echo esc_html($atts['subtitle']); ?></p>
                </div>

                <div id="petcare-form-alert" class="petcare-alert petcare-hidden" role="alert" aria-live="assertive"></div>

                <form id="petcare-lead-form" class="petcare-form" novalidate>
                <div class="petcare-hp-wrap" aria-hidden="true" style="display:none !important;">
                    <label for="petcare_hp_website">Website URL (Leave blank)</label>
                    <input type="text" id="petcare_hp_website" name="petcare_hp_website" tabindex="-1" autocomplete="off">
                </div>

                <div class="petcare-form-grid">
                    <div class="petcare-form-group">
                        <label for="petcare_lead_name" class="petcare-label">
                            Họ và Tên Chủ Nuôi <span class="petcare-required" aria-hidden="true">*</span>
                        </label>
                        <input type="text" id="petcare_lead_name" name="lead_name" class="petcare-input"
                               placeholder="Ví dụ: Nguyễn Văn An" required aria-required="true">
                        <span class="petcare-error-text" id="error_lead_name"></span>
                    </div>

                    <div class="petcare-form-group">
                        <label for="petcare_phone" class="petcare-label">
                            Số Điện Thoại Liên Hệ <span class="petcare-required" aria-hidden="true">*</span>
                        </label>
                        <input type="tel" id="petcare_phone" name="phone" class="petcare-input"
                               placeholder="Ví dụ: 0912345678" pattern="^0[0-9]{8,10}$" required aria-required="true">
                        <span class="petcare-error-text" id="error_phone"></span>
                    </div>
                </div>

                <div class="petcare-form-grid">
                    <div class="petcare-form-group">
                        <label for="petcare_email" class="petcare-label">Địa Chỉ Email (Tùy chọn)</label>
                        <input type="email" id="petcare_email" name="email" class="petcare-input"
                               placeholder="email@example.com">
                        <span class="petcare-error-text" id="error_email"></span>
                    </div>

                    <div class="petcare-form-group">
                        <label for="petcare_service_type" class="petcare-label">Dịch Vụ Quan Tâm</label>
                        <select id="petcare_service_type" name="service_type" class="petcare-select">
                            <?php if (!empty($crm_services)): ?>
                                <?php foreach ($crm_services as $srv): ?>
                                    <?php
                                    $sname = $srv['service_name'] ?? '';
                                    $price = isset($srv['standard_price']) ? number_format((float)$srv['standard_price'], 0, ',', '.') . 'đ' : '';
                                    ?>
                                    <option value="<?php echo esc_attr($sname); ?>">
                                        <?php echo esc_html($sname . ($price ? " ({$price})" : '')); ?>
                                    </option>
                                <?php endforeach; ?>
                                <option value="Tư Vấn Thẻ Hội Viên Tiết Kiệm">Đăng Ký Gói Thẻ Hội Viên VIP / Family Plan</option>
                            <?php else: ?>
                                <option value="Tắm Spa & Cắt Tỉa Lông Toàn Diện">Tắm Spa & Cắt Tỉa Lông Toàn Diện (Grooming)</option>
                                <option value="Khám Sức Khỏe & Chẩn Đoán Lâm Sàng">Khám Sức Khỏe & Thú Y Lâm Sàng</option>
                                <option value="Tiêm Phòng Vắc-xin & Tẩy Giun Định Kỳ">Tiêm Phòng Vắc-xin & Phòng Bệnh</option>
                                <option value="Khách Sạn Thú Cưng Lưu Trú">Khách Sạn & Trông Giữ Thú Cưng (Pet Hotel)</option>
                                <option value="Tư Vấn Thẻ Hội Viên Tiết Kiệm">Đăng Ký Gói Thẻ Hội Viên VIP / Family Plan</option>
                            <?php endif; ?>
                        </select>
                    </div>
                </div>

                <div class="petcare-form-group">
                    <label for="petcare_pet_info" class="petcare-label">Thông Tin Bé Cưng & Yêu Cầu Đặc Biệt</label>
                    <textarea id="petcare_pet_info" name="pet_info" class="petcare-textarea" rows="3"
                              placeholder="Ví dụ: Bé Poodle 2 tuổi, nặng 4.5kg, cần tắm cắt lông tròn kiểu gấu Teddy và bấm móng..."></textarea>
                </div>

                <div class="petcare-submit-wrap">
                    <button type="submit" id="petcare-submit-btn" class="petcare-submit-button">
                        <span class="petcare-btn-text"><?php echo esc_html($atts['button_text']); ?></span>
                        <span class="petcare-spinner petcare-hidden" aria-hidden="true"></span>
                    </button>
                </div>

                <div class="petcare-privacy-notice">
                    🔒 <em>Thông tin cá nhân được bảo mật và đồng bộ trực tiếp về PetCare CRM.</em>
                </div>
                </form>
            </div>
        </div>
        <?php
        return ob_get_clean();
    }

    public function register_rest_routes() {
        register_rest_route('petcare/v1', '/lead', [
            'methods'             => 'POST',
            'callback'            => [$this, 'handle_lead_submission'],
            'permission_callback' => '__return_true',
        ]);
    }

    public function handle_lead_submission(WP_REST_Request $request) {
        $nonce = $request->get_header('X-WP-Nonce');
        if (!wp_verify_nonce($nonce, 'wp_rest')) {
            return new WP_REST_Response([
                'success' => false,
                'message' => 'Phiên làm việc đã hết hạn. Vui lòng tải lại trang và thử lại.',
            ], 403);
        }

        $hp_field = $request->get_param('petcare_hp_website');
        if (!empty($hp_field)) {
            return new WP_REST_Response([
                'success' => true,
                'message' => 'Cảm ơn bạn đã liên hệ. Đội ngũ PetCare sẽ phản hồi sớm nhất!',
                'lead_id' => 'LEAD-BOT-TRAPPED',
            ], 200);
        }

        $client_ip = sanitize_text_field($_SERVER['REMOTE_ADDR'] ?? '127.0.0.1');
        $transient_key = 'petcare_rl_' . md5($client_ip);
        $request_count = get_transient($transient_key);

        if ($request_count !== false && (int)$request_count >= 15) {
            return new WP_REST_Response([
                'success' => false,
                'message' => 'Bạn đã gửi yêu cầu quá nhiều lần. Vui lòng đợi ít phút trước khi gửi lại.',
            ], 429);
        }

        $lead_name    = sanitize_text_field($request->get_param('lead_name'));
        $phone        = sanitize_text_field($request->get_param('phone'));
        $email        = sanitize_email($request->get_param('email'));
        $service_type = sanitize_text_field($request->get_param('service_type'));
        $pet_info     = sanitize_textarea_field($request->get_param('pet_info'));

        if (empty($lead_name)) {
            return new WP_REST_Response(['success' => false, 'message' => 'Vui lòng nhập họ và tên của bạn.'], 400);
        }
        if (empty($phone)) {
            return new WP_REST_Response(['success' => false, 'message' => 'Vui lòng nhập số điện thoại liên hệ.'], 400);
        }

        $cleaned_phone = preg_replace('/[\s\-\.]/', '', $phone);
        if (strpos($cleaned_phone, '+84') === 0) {
            $cleaned_phone = '0' . substr($cleaned_phone, 3);
        }

        if (!preg_match('/^0[0-9]{8,10}$/', $cleaned_phone)) {
            return new WP_REST_Response([
                'success' => false,
                'message' => 'Số điện thoại không hợp lệ. Vui lòng nhập số điện thoại di động Việt Nam (ví dụ: 0912345678).',
            ], 400);
        }

        $cfg = self::get_crm_config();
        if (empty($cfg['crm_url'])) {
            return new WP_REST_Response([
                'success' => false,
                'message' => 'Hệ thống CRM chưa được cấu hình. Vui lòng liên hệ quản trị viên website.',
            ], 500);
        }

        $res = $this->dispatch_lead_to_crm([
            'lead_name'    => $lead_name,
            'phone'        => $cleaned_phone,
            'email'        => $email,
            'service_type' => $service_type,
            'pet_notes'    => $pet_info,
            'lead_source'  => $cfg['source'],
        ], 'Lead Form');

        if (!empty($res['success'])) {
            set_transient($transient_key, ($request_count ? (int)$request_count + 1 : 1), 600);
            return new WP_REST_Response($res, 200);
        }
        return new WP_REST_Response(['success' => false, 'message' => $res['message'] ?? 'Lỗi gửi dữ liệu CRM.'], (int)($res['http_status'] ?? 400));
    }

    public static function get_field_mapping() {
        $defaults = [
            'cf7_enabled'      => 1,
            'lead_name'        => 'your-name',
            'phone'            => 'your-phone',
            'email'            => 'your-email',
            'service_type'     => 'your-service',
            'pet_notes'        => 'your-message',
            'default_priority' => 'Medium',
        ];
        $saved = get_option('petcare_cf7_field_mapping', []);
        if (!is_array($saved)) {
            $saved = [];
        }
        return wp_parse_args($saved, $defaults);
    }

    private function dispatch_lead_to_crm(array $input, $channel = 'Lead Form') {
        $cfg = self::get_crm_config();
        $map = self::get_field_mapping();
        $lead_name    = sanitize_text_field($input['lead_name'] ?? '');
        $cleaned_phone = preg_replace('/[\s\.\-]/', '', sanitize_text_field($input['phone'] ?? ''));
        $email        = sanitize_email($input['email'] ?? '');
        $service_type = sanitize_text_field($input['service_type'] ?? '');
        $pet_info     = sanitize_textarea_field($input['pet_notes'] ?? '');
        $lead_source  = sanitize_text_field($input['lead_source'] ?? $cfg['source']);
        $priority     = sanitize_text_field($input['priority'] ?? ($map['default_priority'] ?: 'Medium'));

        $initial_pet_info = '';
        if (!empty($service_type)) {
            $initial_pet_info .= "Dịch vụ quan tâm: {$service_type}. ";
        }
        if (!empty($pet_info)) {
            $initial_pet_info .= "Ghi chú: {$pet_info}";
        }
        $initial_pet_info = trim($initial_pet_info);

        $frappe_payload = [
            'lead_name'        => $lead_name,
            'phone'            => $cleaned_phone,
            'email'            => !empty($email) ? $email : null,
            'lead_source'      => $lead_source,
            'priority'         => in_array($priority, ['Low', 'Medium', 'High'], true) ? $priority : 'Medium',
            'initial_pet_info' => !empty($initial_pet_info) ? $initial_pet_info : null,
        ];

        $has_token = !empty($cfg['api_key']) && !empty($cfg['api_secret']);
        $frappe_endpoint = $has_token
            ? ($cfg['crm_url'] . '/api/method/petcare_crm.api.create_lead')
            : ($cfg['crm_url'] . '/api/method/petcare_crm.api.submit_website_lead');

        if (!$has_token) {
            $frappe_payload = [
                'lead_name'    => $lead_name,
                'phone'        => $cleaned_phone,
                'email'        => !empty($email) ? $email : null,
                'service_type' => $service_type,
                'pet_notes'    => $pet_info,
            ];
        }

        $headers = [
            'Content-Type' => 'application/json',
            'Accept'       => 'application/json',
        ];
        if ($has_token) {
            $headers['Authorization'] = 'token ' . $cfg['api_key'] . ':' . $cfg['api_secret'];
        }

        $response = wp_remote_post($frappe_endpoint, [
            'method'    => 'POST',
            'headers'   => $headers,
            'body'      => wp_json_encode($frappe_payload),
            'timeout'   => 15,
            'sslverify' => self::should_verify_ssl($cfg['crm_url']),
        ]);

        if (is_wp_error($response)) {
            self::log_sync_event($channel, $lead_name, 'Failed', 0, '', $response->get_error_message());
            return [
                'success'     => false,
                'http_status' => 502,
                'message'     => 'Không thể kết nối đến máy chủ PetCare CRM. Vui lòng thử lại sau.',
            ];
        }

        $http_code = wp_remote_retrieve_response_code($response);
        $body      = wp_remote_retrieve_body($response);
        $data      = json_decode($body, true);

        if ($http_code >= 200 && $http_code < 300) {
            $lead_id = $data['message']['lead_id'] ?? 'LEAD-NEW';
            self::log_sync_event($channel, $lead_name . ' (' . $cleaned_phone . ')', 'Success', $http_code, $lead_id, 'Tạo Lead thành công');
            return [
                'success' => true,
                'lead_id' => $lead_id,
                'message' => "Đăng ký thành công! Mã hồ sơ tư vấn của bạn là [{$lead_id}]. Bác sĩ/Tư vấn viên PetCare sẽ liên hệ trong ít phút.",
            ];
        }

        $error_message = 'Đã có lỗi xảy ra khi ghi nhận hồ sơ. Vui lòng kiểm tra lại thông tin.';
        if (isset($data['message']) && is_string($data['message'])) {
            $error_message = $data['message'];
        } elseif (isset($data['exc_type']) && $data['exc_type'] === 'ValidationError') {
            $error_message = 'Thông tin gửi lên không hợp lệ hoặc số điện thoại đã có hồ sơ đang xử lý.';
        }
        self::log_sync_event($channel, $lead_name, 'Failed', $http_code, '', $error_message);
        return ['success' => false, 'http_status' => 400, 'message' => $error_message];
    }

    public function handle_cf7_submission($contact_form) {
        $map = self::get_field_mapping();
        if (empty($map['cf7_enabled'])) {
            return;
        }
        if (!class_exists('WPCF7_Submission')) {
            return;
        }
        $submission = WPCF7_Submission::get_instance();
        if (!$submission) {
            return;
        }
        $posted = $submission->get_posted_data();
        if (!is_array($posted)) {
            return;
        }

        $pick = function($field_key) use ($posted, $map) {
            $cf7_name = $map[$field_key] ?? '';
            if (!$cf7_name || !isset($posted[$cf7_name])) {
                return '';
            }
            $val = $posted[$cf7_name];
            if (is_array($val)) {
                return implode(', ', array_map('sanitize_text_field', $val));
            }
            return sanitize_text_field((string)$val);
        };

        $lead_name = $pick('lead_name');
        $phone     = $pick('phone');
        if (empty($lead_name) || empty($phone)) {
            return;
        }

        $form_title = is_object($contact_form) && method_exists($contact_form, 'title')
            ? $contact_form->title()
            : 'Contact Form 7';

        $cfg = self::get_crm_config();
        $pet_notes = $pick('pet_notes');
        $cf7_note_prefix = '[Contact Form 7: ' . $form_title . ']';
        $combined_notes = trim($cf7_note_prefix . ($pet_notes !== '' ? ' ' . $pet_notes : ''));

        $this->dispatch_lead_to_crm([
            'lead_name'    => $lead_name,
            'phone'        => $phone,
            'email'        => $pick('email'),
            'service_type' => $pick('service_type'),
            'pet_notes'    => $combined_notes,
            'lead_source'  => $cfg['source'] ?: 'Website WordPress',
            'priority'     => $map['default_priority'] ?? 'Medium',
        ], 'Contact Form 7');
    }

    public function add_admin_menu() {
        add_menu_page(
            'PetCare CRM Connector',
            'PetCare CRM',
            'manage_options',
            'petcare-crm-settings',
            [$this, 'render_admin_settings_page'],
            'dashicons-pets',
            56
        );
        add_options_page(
            'Cấu Hình PetCare CRM',
            'PetCare CRM',
            'manage_options',
            'petcare-crm-settings',
            [$this, 'render_admin_settings_page']
        );
    }

    public function register_settings() {
        register_setting('petcare_crm_options', 'petcare_crm_url', 'esc_url_raw');
        register_setting('petcare_crm_options', 'petcare_api_key', 'sanitize_text_field');
        register_setting('petcare_crm_options', 'petcare_api_secret', 'sanitize_text_field');
        register_setting('petcare_crm_options', 'petcare_lead_source', 'sanitize_text_field');
        register_setting('petcare_crm_options', 'petcare_wc_sync_enabled', 'absint');
        register_setting('petcare_crm_options', 'petcare_wc_webhook_secret', 'sanitize_text_field');
        register_setting('petcare_crm_mapping_options', 'petcare_cf7_field_mapping', [
            'sanitize_callback' => function($val) {
                $val = is_array($val) ? $val : [];
                return [
                    'cf7_enabled'      => !empty($val['cf7_enabled']) ? 1 : 0,
                    'lead_name'        => sanitize_text_field($val['lead_name'] ?? 'your-name'),
                    'phone'            => sanitize_text_field($val['phone'] ?? 'your-phone'),
                    'email'            => sanitize_text_field($val['email'] ?? 'your-email'),
                    'service_type'     => sanitize_text_field($val['service_type'] ?? 'your-service'),
                    'pet_notes'        => sanitize_text_field($val['pet_notes'] ?? 'your-message'),
                    'default_priority' => sanitize_text_field($val['default_priority'] ?? 'Medium'),
                ];
            },
        ]);
    }

    public function ajax_test_connection() {
        check_ajax_referer('petcare_admin_nonce', 'nonce');
        if (!current_user_can('manage_options')) {
            wp_send_json_error(['message' => 'Không đủ quyền.'], 403);
        }

        $cfg = self::get_crm_config();
        $url_input = isset($_POST['crm_url']) ? esc_url_raw(wp_unslash($_POST['crm_url'])) : $cfg['crm_url'];
        $key_input = isset($_POST['api_key']) ? sanitize_text_field(wp_unslash($_POST['api_key'])) : $cfg['api_key'];
        $sec_input = isset($_POST['api_secret']) ? sanitize_text_field(wp_unslash($_POST['api_secret'])) : $cfg['api_secret'];

        $url = rtrim($url_input ?: $cfg['crm_url'], '/');
        if (empty($url) || empty($key_input) || empty($sec_input) || strpos($sec_input, '••••') !== false) {
            $key_input = $cfg['api_key'];
            $sec_input = $cfg['api_secret'];
        }
        if (empty($url) || empty($key_input) || empty($sec_input)) {
            wp_send_json_error(['message' => 'Vui lòng nhập đầy đủ CRM URL, API Key và API Secret trước khi kiểm tra.']);
        }

        $resp = wp_remote_post($url . '/api/method/petcare_crm.api.ping_integration', [
            'headers' => [
                'Content-Type'  => 'application/json',
                'Accept'        => 'application/json',
                'Authorization' => 'token ' . $key_input . ':' . $sec_input,
            ],
            'body'      => '{}',
            'timeout'   => 12,
            'sslverify' => self::should_verify_ssl($url),
        ]);

        if (is_wp_error($resp)) {
            self::log_sync_event('Test Connection', $url, 'Failed', 0, '', $resp->get_error_message());
            wp_send_json_error(['message' => 'Lỗi kết nối: ' . $resp->get_error_message()]);
        }

        $code = (int)wp_remote_retrieve_response_code($resp);
        $body = json_decode(wp_remote_retrieve_body($resp), true);
        if ($code >= 200 && $code < 300 && !empty($body['message']['connected'])) {
            $m = $body['message'];
            $msg = sprintf(
                'Kết nối thành công! Tài khoản CRM: %s | Dịch vụ hoạt động: %d | Woo Sync: %s | Woo Secret: %s',
                $m['user'] ?? 'N/A',
                (int)($m['service_count'] ?? 0),
                !empty($m['woocommerce_sync_enabled']) ? 'Bật' : 'Tắt',
                !empty($m['has_woocommerce_secret']) ? 'Đã cấu hình' : 'Chưa đặt'
            );
            self::log_sync_event('Test Connection', $url, 'Success', $code, $m['user'] ?? '', $msg);
            wp_send_json_success(['message' => $msg, 'details' => $m]);
        }

        $err = $body['exception'] ?? $body['message'] ?? ('HTTP ' . $code);
        self::log_sync_event('Test Connection', $url, 'Failed', $code, '', is_string($err) ? $err : wp_json_encode($err));
        wp_send_json_error(['message' => 'CRM từ chối kết nối (' . $code . '): ' . (is_string($err) ? $err : wp_json_encode($err))]);
    }

    public function ensure_service_media_map() {
        $map = get_option('petcare_woo_media_map', []);
        if (!is_array($map)) {
            $map = [];
        }
        $files = [
            'grooming' => PETCARE_LEAD_PLUGIN_DIR . 'assets/images/grooming.jpg',
            'spa'      => PETCARE_LEAD_PLUGIN_DIR . 'assets/images/spa.jpg',
            'clinic'   => PETCARE_LEAD_PLUGIN_DIR . 'assets/images/clinic.jpg',
        ];
        if (!function_exists('media_sideload_image')) {
            require_once ABSPATH . 'wp-admin/includes/media.php';
            require_once ABSPATH . 'wp-admin/includes/file.php';
            require_once ABSPATH . 'wp-admin/includes/image.php';
        }
        $upload_dir = wp_upload_dir();
        foreach ($files as $key => $src_path) {
            if (!empty($map[$key]) && get_post_status((int)$map[$key])) {
                continue;
            }
            if (!file_exists($src_path) || empty($upload_dir['path'])) {
                continue;
            }
            $filename = "petcare-service-{$key}.jpg";
            $dest_path = trailingslashit($upload_dir['path']) . $filename;
            if (!copy($src_path, $dest_path)) {
                continue;
            }
            $filetype = wp_check_filetype($filename, null);
            $att_id = wp_insert_attachment([
                'guid'           => trailingslashit($upload_dir['url']) . $filename,
                'post_mime_type' => $filetype['type'] ?: 'image/jpeg',
                'post_title'     => 'PetCare Service ' . ucfirst($key),
                'post_content'   => '',
                'post_status'    => 'inherit',
            ], $dest_path);
            if (!is_wp_error($att_id) && $att_id) {
                $attach_data = wp_generate_attachment_metadata($att_id, $dest_path);
                wp_update_attachment_metadata($att_id, $attach_data);
                $map[$key] = (int)$att_id;
            }
        }
        update_option('petcare_woo_media_map', $map, false);
        return $map;
    }

    public function pick_service_image_id($media_map, $sku, $name, $cat_name) {
        $text = strtolower($sku . ' ' . $name . ' ' . $cat_name);
        if (strpos($text, 'vaccine') !== false || strpos($text, 'checkup') !== false || strpos($text, 'khám') !== false || strpos($text, 'tiêm') !== false || strpos($text, 'clinic') !== false || strpos($text, 'tẩy') !== false || strpos($text, 'răng') !== false) {
            return (int)($media_map['clinic'] ?? 0);
        }
        if (strpos($text, 'spa') !== false || strpos($text, 'tắm') !== false || strpos($text, 'bath') !== false || strpos($text, 'hotel') !== false || strpos($text, 'lưu trú') !== false) {
            return (int)($media_map['spa'] ?? 0);
        }
        return (int)($media_map['grooming'] ?? 0);
    }

    public function ajax_sync_services_to_woo() {
        check_ajax_referer('petcare_admin_nonce', 'nonce');
        if (!current_user_can('manage_options')) {
            wp_send_json_error(['message' => 'Không đủ quyền.'], 403);
        }
        if (!class_exists('WC_Product_Simple')) {
            wp_send_json_error(['message' => 'WooCommerce chưa được cài đặt hoặc chưa kích hoạt trên WordPress.']);
        }

        delete_transient('petcare_crm_services_cache');
        $services = $this->fetch_crm_services();
        if (empty($services)) {
            wp_send_json_error(['message' => 'Không lấy được danh mục dịch vụ từ PetCare CRM. Hãy kiểm tra kết nối ở Tab 1 trước.']);
        }

        $media_map = $this->ensure_service_media_map();
        $created = 0;
        $updated = 0;
        foreach ($services as $srv) {
            $sku = sanitize_text_field($srv['service_code'] ?? $srv['name'] ?? '');
            $name = sanitize_text_field($srv['service_name'] ?? $sku);
            $price = (string)floatval($srv['standard_price'] ?? 0);
            $desc = sanitize_textarea_field($srv['description'] ?? ('Dịch vụ chuẩn PetCare CRM: ' . $name));
            $cat_name = sanitize_text_field($srv['category'] ?? 'Dịch vụ PetCare');
            if (!$sku || !$name) {
                continue;
            }

            $existing_id = wc_get_product_id_by_sku($sku);
            if ($existing_id) {
                $product = wc_get_product($existing_id);
                $updated++;
            } else {
                $product = new WC_Product_Simple();
                $product->set_sku($sku);
                $created++;
            }

            $product->set_name($name);
            $product->set_regular_price($price);
            $product->set_price($price);
            $product->set_description($desc);
            $product->set_short_description($desc);
            $product->set_status('publish');
            $product->set_catalog_visibility('visible');
            $product->set_virtual(true);

            $img_id = $this->pick_service_image_id($media_map, $sku, $name, $cat_name);
            if ($img_id && !$product->get_image_id()) {
                $product->set_image_id($img_id);
            }

            $term = term_exists($cat_name, 'product_cat');
            if (!$term) {
                $term = wp_insert_term($cat_name, 'product_cat');
            }
            if (!is_wp_error($term) && !empty($term['term_id'])) {
                $product->set_category_ids([(int)$term['term_id']]);
            }

            $product->save();
        }

        $msg = "Đồng bộ xong từ PetCare CRM: tạo mới {$created} sản phẩm, cập nhật {$updated} sản phẩm (SKU khớp service_code).";
        self::log_sync_event('Catalog Sync', 'PetCare Service -> WooCommerce', 'Success', 200, "C:{$created}/U:{$updated}", $msg);
        wp_send_json_success(['message' => $msg, 'created' => $created, 'updated' => $updated]);
    }

    public function ajax_clear_sync_logs() {
        check_ajax_referer('petcare_admin_nonce', 'nonce');
        if (!current_user_can('manage_options')) {
            wp_send_json_error(['message' => 'Không đủ quyền.'], 403);
        }
        update_option('petcare_crm_sync_logs', [], false);
        wp_send_json_success(['message' => 'Đã xóa nhật ký đồng bộ.']);
    }

    public function render_admin_settings_page() {
        $active_tab = isset($_GET['tab']) ? sanitize_key($_GET['tab']) : 'connection';
        $cfg = self::get_crm_config();
        $using_constants = defined('PETCARE_CRM_URL') && defined('PETCARE_API_KEY');
        $admin_nonce = wp_create_nonce('petcare_admin_nonce');
        $logs = get_option('petcare_crm_sync_logs', []);
        if (!is_array($logs)) {
            $logs = [];
        }
        ?>
        <div class="wrap">
            <h1>🐾 PetCare CRM Connector & WooCommerce Integration</h1>
            <p>Quản lý toàn bộ kết nối giữa <strong>WordPress / WooCommerce</strong> và <strong>Frappe PetCare CRM</strong> trực tiếp trên giao diện.</p>

            <h2 class="nav-tab-wrapper">
                <a href="?page=petcare-crm-settings&tab=connection" class="nav-tab <?php echo $active_tab === 'connection' ? 'nav-tab-active' : ''; ?>">1. Kết nối & Bảo mật</a>
                <a href="?page=petcare-crm-settings&tab=catalog" class="nav-tab <?php echo $active_tab === 'catalog' ? 'nav-tab-active' : ''; ?>">2. Đồng bộ Dịch vụ ↔ WooCommerce</a>
                <a href="?page=petcare-crm-settings&tab=mapping" class="nav-tab <?php echo $active_tab === 'mapping' ? 'nav-tab-active' : ''; ?>">3. Ánh xạ Dữ liệu (CF7 → CRM)</a>
                <a href="?page=petcare-crm-settings&tab=logs" class="nav-tab <?php echo $active_tab === 'logs' ? 'nav-tab-active' : ''; ?>">4. Nhật ký Đồng bộ (<?php echo count($logs); ?>)</a>
            </h2>

            <?php if ($active_tab === 'connection'): ?>
                <?php if ($using_constants): ?>
                    <div class="notice notice-info"><p><strong>Lưu ý bảo mật:</strong> Hệ thống đang dùng hằng số từ <code>wp-config.php</code>.</p></div>
                <?php endif; ?>

                <form method="post" action="options.php" style="margin-top:16px;">
                    <?php settings_fields('petcare_crm_options'); ?>
                    <table class="form-table" role="presentation">
                        <tr>
                            <th scope="row"><label for="petcare_crm_url">URL Máy Chủ Frappe CRM</label></th>
                            <td>
                                <input name="petcare_crm_url" type="url" id="petcare_crm_url"
                                       value="<?php echo esc_attr($cfg['crm_url']); ?>"
                                       class="regular-text" <?php echo defined('PETCARE_CRM_URL') ? 'readonly' : ''; ?> required>
                                <p class="description">Trong Docker nội bộ: <code>http://frontend:8080</code> hoặc <code>http://host.docker.internal:8080</code>.</p>
                            </td>
                        </tr>
                        <tr>
                            <th scope="row"><label for="petcare_api_key">Frappe API Key</label></th>
                            <td>
                                <input name="petcare_api_key" type="text" id="petcare_api_key"
                                       value="<?php echo esc_attr(defined('PETCARE_API_KEY') ? '••••••••••••••••' : get_option('petcare_api_key', '')); ?>"
                                       class="regular-text" <?php echo defined('PETCARE_API_KEY') ? 'readonly' : ''; ?>>
                                <p class="description">Lấy tại Frappe Desk → <strong>Trung tâm API &amp; Fields → Tab 2 (API Keys)</strong>.</p>
                            </td>
                        </tr>
                        <tr>
                            <th scope="row"><label for="petcare_api_secret">Frappe API Secret</label></th>
                            <td>
                                <input name="petcare_api_secret" type="password" id="petcare_api_secret"
                                       value="<?php echo esc_attr(defined('PETCARE_API_SECRET') ? '••••••••••••••••' : get_option('petcare_api_secret', '')); ?>"
                                       class="regular-text" <?php echo defined('PETCARE_API_SECRET') ? 'readonly' : ''; ?>>
                            </td>
                        </tr>
                        <tr>
                            <th scope="row"><label for="petcare_lead_source">Nguồn Khách Hàng (Lead Source)</label></th>
                            <td>
                                <input name="petcare_lead_source" type="text" id="petcare_lead_source"
                                       value="<?php echo esc_attr($cfg['source']); ?>" class="regular-text">
                            </td>
                        </tr>
                        <tr>
                            <th scope="row">Đồng Bộ Đơn WooCommerce</th>
                            <td>
                                <label>
                                    <input name="petcare_wc_sync_enabled" type="hidden" value="0">
                                    <input name="petcare_wc_sync_enabled" type="checkbox" value="1" <?php checked(1, (int)get_option('petcare_wc_sync_enabled', 1)); ?>>
                                    Tự động gửi đơn hàng mới &amp; thay đổi trạng thái sang PetCare CRM (HMAC-SHA256)
                                </label>
                            </td>
                        </tr>
                        <tr>
                            <th scope="row"><label for="petcare_wc_webhook_secret">WooCommerce Webhook Secret</label></th>
                            <td>
                                <input name="petcare_wc_webhook_secret" type="password" id="petcare_wc_webhook_secret"
                                       value="<?php echo esc_attr(defined('PETCARE_WC_WEBHOOK_SECRET') ? '••••••••••••••••' : get_option('petcare_wc_webhook_secret', '')); ?>"
                                       class="regular-text" <?php echo defined('PETCARE_WC_WEBHOOK_SECRET') ? 'readonly' : ''; ?>>
                                <p class="description">Phải khớp với Secret trong Frappe → <strong>Cài đặt Tích hợp &amp; Webhook</strong>.</p>
                            </td>
                        </tr>
                    </table>

                    <p class="submit" style="display:flex; gap:10px; align-items:center;">
                        <?php if (!$using_constants) submit_button('Lưu Cấu Hình Kết Nối', 'primary', 'submit', false); ?>
                        <button type="button" id="petcare-test-conn-btn" class="button button-secondary">🔌 Kiểm Tra Kết Nối CRM Ngay</button>
                    </p>
                </form>

                <div id="petcare-test-conn-result" style="display:none; padding:12px 16px; border-radius:6px; margin:12px 0;"></div>

                <hr>
                <h3>Shortcode Nhúng Form Đặt Lịch</h3>
                <p>Chèn trực tiếp vào bất kỳ trang WordPress nào bằng Shortcode: <code>[petcare_lead_form]</code></p>

            <?php elseif ($active_tab === 'catalog'): ?>
                <div style="margin-top:16px; background:#fff; padding:20px; border:1px solid #ccd0d4; border-radius:6px;">
                    <h3>Đồng Bộ Danh Mục Dịch Vụ từ PetCare CRM → Cửa Hàng WooCommerce</h3>
                    <p>Mỗi <code>PetCare Service</code> trên CRM sẽ được tạo/cập nhật thành một Sản phẩm WooCommerce có <strong>SKU = <code>service_code</code></strong> và giá bán niêm yết (VNĐ) khớp 100%.</p>
                    <p>
                        <button type="button" id="petcare-sync-services-btn" class="button button-primary">🔄 Đồng Bộ Dịch Vụ Sang WooCommerce Ngay</button>
                    </p>
                    <div id="petcare-sync-services-result" style="display:none; padding:12px 16px; border-radius:6px; margin:12px 0;"></div>

                    <?php if (function_exists('wc_get_products')): ?>
                        <?php $products = wc_get_products(['limit' => 50, 'status' => 'publish']); ?>
                        <h4>Sản Phẩm WooCommerce Hiện Có (<?php echo count($products); ?>)</h4>
                        <table class="widefat striped">
                            <thead><tr><th>ID</th><th>SKU (Mã CRM)</th><th>Tên Dịch Vụ / Sản Phẩm</th><th>Giá (VNĐ)</th><th>Trạng thái</th></tr></thead>
                            <tbody>
                            <?php if (empty($products)): ?>
                                <tr><td colspan="5">Chưa có sản phẩm nào. Hãy bấm nút "Đồng Bộ Dịch Vụ Sang WooCommerce Ngay" ở trên.</td></tr>
                            <?php else: ?>
                                <?php foreach ($products as $p): ?>
                                    <tr>
                                        <td>#<?php echo (int)$p->get_id(); ?></td>
                                        <td><code><?php echo esc_html($p->get_sku() ?: '—'); ?></code></td>
                                        <td><?php echo esc_html($p->get_name()); ?></td>
                                        <td><?php echo number_format((float)$p->get_price(), 0, ',', '.'); ?> đ</td>
                                        <td><?php echo esc_html($p->get_status()); ?></td>
                                    </tr>
                                <?php endforeach; ?>
                            <?php endif; ?>
                            </tbody>
                        </table>
                    <?php else: ?>
                        <div class="notice notice-warning"><p>WooCommerce chưa được kích hoạt.</p></div>
                    <?php endif; ?>
                </div>

            <?php elseif ($active_tab === 'mapping'): ?>
                <?php $map = self::get_field_mapping(); ?>
                <div style="margin-top:16px; background:#fff; padding:20px; border:1px solid #ccd0d4; border-radius:6px;">
                    <h3>Ánh xạ Trường Dữ liệu Contact Form 7 → PetCare Lead (CRM)</h3>
                    <p>Cấu hình trực tiếp trên giao diện tên trường (tag) trong <strong>Contact Form 7</strong> sẽ ánh xạ vào từng trường của <code>PetCare Lead</code> khi khách gửi form.</p>
                    <form method="post" action="options.php">
                        <?php settings_fields('petcare_crm_mapping_options'); ?>
                        <table class="widefat striped" style="max-width:850px; margin-bottom:16px;">
                            <thead>
                                <tr>
                                    <th>Trường Đích trên PetCare CRM (<code>PetCare Lead</code>)</th>
                                    <th>Tên Tag Nguồn trên Contact Form 7</th>
                                    <th>Mô tả</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                                    <td><strong><code>lead_name</code></strong> (Tên khách hàng *)</td>
                                    <td><input type="text" class="regular-text" name="petcare_cf7_field_mapping[lead_name]" value="<?php echo esc_attr($map['lead_name']); ?>"></td>
                                    <td>Mặc định: <code>your-name</code></td>
                                </tr>
                                <tr>
                                    <td><strong><code>phone</code></strong> (Số điện thoại *)</td>
                                    <td><input type="text" class="regular-text" name="petcare_cf7_field_mapping[phone]" value="<?php echo esc_attr($map['phone']); ?>"></td>
                                    <td>Mặc định: <code>your-phone</code></td>
                                </tr>
                                <tr>
                                    <td><strong><code>email</code></strong> (Email)</td>
                                    <td><input type="text" class="regular-text" name="petcare_cf7_field_mapping[email]" value="<?php echo esc_attr($map['email']); ?>"></td>
                                    <td>Mặc định: <code>your-email</code></td>
                                </tr>
                                <tr>
                                    <td><strong><code>initial_pet_info</code></strong> (Dịch vụ quan tâm)</td>
                                    <td><input type="text" class="regular-text" name="petcare_cf7_field_mapping[service_type]" value="<?php echo esc_attr($map['service_type']); ?>"></td>
                                    <td>Mặc định: <code>your-service</code></td>
                                </tr>
                                <tr>
                                    <td><strong><code>initial_pet_info</code></strong> (Ghi chú thú cưng)</td>
                                    <td><input type="text" class="regular-text" name="petcare_cf7_field_mapping[pet_notes]" value="<?php echo esc_attr($map['pet_notes']); ?>"></td>
                                    <td>Mặc định: <code>your-message</code></td>
                                </tr>
                                <tr>
                                    <td><strong><code>priority</code></strong> (Mức ưu tiên mặc định)</td>
                                    <td>
                                        <select name="petcare_cf7_field_mapping[default_priority]">
                                            <?php foreach (['Low', 'Medium', 'High'] as $pr): ?>
                                                <option value="<?php echo esc_attr($pr); ?>" <?php selected($map['default_priority'], $pr); ?>><?php echo esc_html($pr); ?></option>
                                            <?php endforeach; ?>
                                        </select>
                                    </td>
                                    <td>Gán cho Lead tạo từ Contact Form 7</td>
                                </tr>
                                <tr>
                                    <td><strong>Kích hoạt đồng bộ CF7</strong></td>
                                    <td colspan="2">
                                        <label>
                                            <input type="hidden" name="petcare_cf7_field_mapping[cf7_enabled]" value="0">
                                            <input type="checkbox" name="petcare_cf7_field_mapping[cf7_enabled]" value="1" <?php checked(1, (int)$map['cf7_enabled']); ?>>
                                            Tự động đẩy dữ liệu khi khách gửi bất kỳ biểu mẫu Contact Form 7 nào khớp các tag trên
                                        </label>
                                    </td>
                                </tr>
                            </tbody>
                        </table>
                        <?php submit_button('Lưu Cấu Hình Ánh Xạ Dữ Liệu'); ?>
                    </form>

                    <?php if (class_exists('WPCF7_ContactForm')): ?>
                        <?php $cf7_forms = WPCF7_ContactForm::find(['posts_per_page' => 20]); ?>
                        <hr>
                        <h4>Biểu mẫu Contact Form 7 hiện có trên WordPress (<?php echo count($cf7_forms); ?>)</h4>
                        <?php if (empty($cf7_forms)): ?>
                            <p>Chưa có biểu mẫu Contact Form 7 nào.</p>
                        <?php else: ?>
                            <ul>
                                <?php foreach ($cf7_forms as $cf): ?>
                                    <?php $tags = method_exists($cf, 'scan_form_tags') ? array_filter(array_map(function($t){ return $t->name; }, $cf->scan_form_tags())) : []; ?>
                                    <li><strong>#<?php echo (int)$cf->id(); ?> — <?php echo esc_html($cf->title()); ?></strong>
                                        (Tags: <code><?php echo esc_html(implode(', ', $tags)); ?></code>)
                                    </li>
                                <?php endforeach; ?>
                            </ul>
                        <?php endif; ?>
                    <?php else: ?>
                        <div class="notice notice-warning"><p>Plugin <strong>Contact Form 7</strong> chưa được kích hoạt. Vào <em>Plugins</em> để kích hoạt Contact Form 7.</p></div>
                    <?php endif; ?>
                </div>

            <?php elseif ($active_tab === 'logs'): ?>
                <div style="margin-top:16px;">
                    <p>
                        <button type="button" id="petcare-clear-logs-btn" class="button">🗑 Xóa Nhật Ký</button>
                    </p>
                    <table class="widefat striped">
                        <thead><tr><th>Thời gian</th><th>Kênh</th><th>Tham chiếu</th><th>Trạng thái</th><th>HTTP</th><th>Mã CRM</th><th>Chi tiết</th></tr></thead>
                        <tbody>
                        <?php if (empty($logs)): ?>
                            <tr><td colspan="7">Chưa có nhật ký đồng bộ nào.</td></tr>
                        <?php else: ?>
                            <?php foreach ($logs as $row): ?>
                                <tr>
                                    <td><?php echo esc_html($row['time'] ?? ''); ?></td>
                                    <td><strong><?php echo esc_html($row['channel'] ?? ''); ?></strong></td>
                                    <td><?php echo esc_html($row['reference'] ?? ''); ?></td>
                                    <td>
                                        <span style="color:<?php echo ($row['status'] ?? '') === 'Success' ? '#15803d' : '#b91c1c'; ?>;font-weight:600;">
                                            <?php echo esc_html($row['status'] ?? ''); ?>
                                        </span>
                                    </td>
                                    <td><code><?php echo (int)($row['http_code'] ?? 0); ?></code></td>
                                    <td><code><?php echo esc_html($row['crm_id'] ?? '—'); ?></code></td>
                                    <td><?php echo esc_html($row['message'] ?? ''); ?></td>
                                </tr>
                            <?php endforeach; ?>
                        <?php endif; ?>
                        </tbody>
                    </table>
                </div>
            <?php endif; ?>
        </div>

        <script>
        (function() {
            const ajaxUrl = <?php echo wp_json_encode(admin_url('admin-ajax.php')); ?>;
            const nonce = <?php echo wp_json_encode($admin_nonce); ?>;

            function showBox(el, ok, text) {
                if (!el) return;
                el.style.display = 'block';
                el.style.background = ok ? '#f0fdf4' : '#fef2f2';
                el.style.border = '1px solid ' + (ok ? '#86efac' : '#fca5a5');
                el.style.color = ok ? '#166534' : '#991b1b';
                el.textContent = text;
            }

            const testBtn = document.getElementById('petcare-test-conn-btn');
            if (testBtn) {
                testBtn.addEventListener('click', async function() {
                    const box = document.getElementById('petcare-test-conn-result');
                    testBtn.disabled = true;
                    showBox(box, true, 'Đang kiểm tra kết nối tới PetCare CRM...');
                    const fd = new FormData();
                    fd.append('action', 'petcare_test_connection');
                    fd.append('nonce', nonce);
                    fd.append('crm_url', (document.getElementById('petcare_crm_url') || {}).value || '');
                    fd.append('api_key', (document.getElementById('petcare_api_key') || {}).value || '');
                    fd.append('api_secret', (document.getElementById('petcare_api_secret') || {}).value || '');
                    try {
                        const r = await fetch(ajaxUrl, { method: 'POST', body: fd });
                        const res = await r.json();
                        showBox(box, !!res.success, (res.data && res.data.message) || 'Đã xong.');
                    } catch (e) {
                        showBox(box, false, 'Lỗi trình duyệt: ' + e.message);
                    } finally {
                        testBtn.disabled = false;
                    }
                });
            }

            const syncBtn = document.getElementById('petcare-sync-services-btn');
            if (syncBtn) {
                syncBtn.addEventListener('click', async function() {
                    const box = document.getElementById('petcare-sync-services-result');
                    syncBtn.disabled = true;
                    showBox(box, true, 'Đang đồng bộ danh mục dịch vụ từ CRM sang WooCommerce...');
                    const fd = new FormData();
                    fd.append('action', 'petcare_sync_services_to_woo');
                    fd.append('nonce', nonce);
                    try {
                        const r = await fetch(ajaxUrl, { method: 'POST', body: fd });
                        const res = await r.json();
                        showBox(box, !!res.success, (res.data && res.data.message) || 'Đã xong.');
                        if (res.success) setTimeout(() => location.reload(), 1200);
                    } catch (e) {
                        showBox(box, false, 'Lỗi trình duyệt: ' + e.message);
                    } finally {
                        syncBtn.disabled = false;
                    }
                });
            }

            const clearBtn = document.getElementById('petcare-clear-logs-btn');
            if (clearBtn) {
                clearBtn.addEventListener('click', async function() {
                    const fd = new FormData();
                    fd.append('action', 'petcare_clear_sync_logs');
                    fd.append('nonce', nonce);
                    await fetch(ajaxUrl, { method: 'POST', body: fd });
                    location.reload();
                });
            }
        })();
        </script>
        <?php
    }
}

add_action('plugins_loaded', ['PetCare_Lead_Capture', 'get_instance']);
