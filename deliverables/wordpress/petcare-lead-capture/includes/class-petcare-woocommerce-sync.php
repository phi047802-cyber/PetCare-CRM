<?php
/**
 * WooCommerce -> PetCare CRM order synchronization + Checkout Pet fields + Admin sync badge.
 *
 * Loaded by PetCare CRM Connector. Remains safely inactive when WooCommerce is absent.
 */

if (!defined('ABSPATH')) {
    exit;
}

class PetCare_WooCommerce_Sync {

    private const RETRY_HOOK = 'petcare_retry_woocommerce_order_sync';
    private const MAX_ATTEMPTS = 3;

    public function __construct() {
        // Order lifecycle webhooks
        add_action('woocommerce_checkout_order_processed', [$this, 'handle_order_created'], 20, 3);
        add_action('woocommerce_store_api_checkout_order_processed', [$this, 'handle_store_api_order'], 20, 1);
        add_action('woocommerce_order_status_changed', [$this, 'handle_status_changed'], 20, 4);
        add_action(self::RETRY_HOOK, [$this, 'retry_sync'], 10, 3);

        // Manual re-sync order action inside WP Admin -> Order Detail
        add_filter('woocommerce_order_actions', [$this, 'register_manual_order_action']);
        add_action('woocommerce_order_action_petcare_sync_order', [$this, 'handle_manual_order_action']);

        // Checkout UI fields for Pet Info (Classic Checkout)
        add_action('woocommerce_after_order_notes', [$this, 'render_checkout_pet_fields']);
        add_action('woocommerce_checkout_create_order', [$this, 'save_checkout_pet_fields'], 10, 2);

        // Display Pet Info & Sync Status in WP Admin Order screen + Order List column
        add_action('woocommerce_admin_order_data_after_billing_address', [$this, 'render_admin_order_pet_box']);
        add_filter('manage_edit-shop_order_columns', [$this, 'add_order_sync_column']);
        add_action('manage_shop_order_posts_custom_column', [$this, 'render_order_sync_column'], 10, 2);
        add_filter('manage_woocommerce_page_wc-orders_columns', [$this, 'add_order_sync_column']);
        add_action('manage_woocommerce_page_wc-orders_custom_column', [$this, 'render_hpos_order_sync_column'], 10, 2);
    }

    public function render_checkout_pet_fields($checkout) {
        if (!function_exists('woocommerce_form_field')) {
            return;
        }
        echo '<div id="petcare_checkout_pet_fields" style="margin-top:20px;padding:16px;border:1px solid #d1d5db;border-radius:8px;background:#f8fafc;">';
        echo '<style>#petcare_checkout_pet_fields select,#petcare_checkout_pet_fields input.input-text{min-height:44px;box-sizing:border-box;width:100%;}</style>';
        echo '<h3 style="margin-top:0;font-size:16px;">🐾 Thông tin Bé Cưng (Tự động tạo hồ sơ trên PetCare CRM)</h3>';

        woocommerce_form_field('petcare_pet_name', [
            'type'        => 'text',
            'class'       => ['form-row-wide'],
            'label'       => 'Tên thú cưng',
            'placeholder' => 'Ví dụ: Bé Bơ, Miu Miu...',
        ], $checkout->get_value('petcare_pet_name'));

        woocommerce_form_field('petcare_pet_species', [
            'type'    => 'select',
            'class'   => ['form-row-first'],
            'label'   => 'Loài',
            'options' => [
                'Dog'    => 'Chó (Dog)',
                'Cat'    => 'Mèo (Cat)',
                'Rabbit' => 'Thỏ (Rabbit)',
                'Other'  => 'Khác (Other)',
            ],
        ], $checkout->get_value('petcare_pet_species') ?: 'Dog');

        woocommerce_form_field('petcare_pet_breed', [
            'type'        => 'text',
            'class'       => ['form-row-last'],
            'label'       => 'Giống / Đặc điểm bé',
            'placeholder' => 'Ví dụ: Poodle 4.5kg',
        ], $checkout->get_value('petcare_pet_breed'));

        echo '<div class="clear"></div></div>';
    }

    public function save_checkout_pet_fields($order, $data) {
        if (!is_object($order)) {
            return;
        }
        if (!empty($_POST['petcare_pet_name'])) {
            $order->update_meta_data('_petcare_pet_name', sanitize_text_field(wp_unslash($_POST['petcare_pet_name'])));
        }
        if (!empty($_POST['petcare_pet_species'])) {
            $order->update_meta_data('_petcare_pet_species', sanitize_text_field(wp_unslash($_POST['petcare_pet_species'])));
        }
        if (!empty($_POST['petcare_pet_breed'])) {
            $order->update_meta_data('_petcare_pet_breed', sanitize_text_field(wp_unslash($_POST['petcare_pet_breed'])));
        }
    }

    public function render_admin_order_pet_box($order) {
        if (!is_object($order)) {
            return;
        }
        $pet_name = $order->get_meta('_petcare_pet_name', true);
        $species  = $order->get_meta('_petcare_pet_species', true);
        $breed    = $order->get_meta('_petcare_pet_breed', true);
        $sync_id  = $order->get_meta('_petcare_crm_sync_id', true);
        $synced_at = $order->get_meta('_petcare_crm_last_synced_at', true);

        echo '<div style="margin-top:12px;padding:10px;background:#f0fdfa;border:1px solid #99f6e4;border-radius:6px;">';
        echo '<strong>🐾 PetCare CRM Sync:</strong><br>';
        echo 'Mã Sync: <code>' . esc_html($sync_id ?: 'Chưa đồng bộ') . '</code>';
        if ($synced_at) {
            echo ' <small>(' . esc_html($synced_at) . ' UTC)</small>';
        }
        if ($pet_name) {
            echo '<br>Bé cưng: <strong>' . esc_html($pet_name) . '</strong> (' . esc_html($species ?: 'Other') . ($breed ? ' - ' . esc_html($breed) : '') . ')';
        }
        echo '</div>';
    }

    public function add_order_sync_column($columns) {
        $columns['petcare_crm_sync'] = 'PetCare CRM';
        return $columns;
    }

    public function render_order_sync_column($column, $post_id) {
        if ($column === 'petcare_crm_sync' && function_exists('wc_get_order')) {
            $this->echo_order_sync_badge(wc_get_order($post_id));
        }
    }

    public function render_hpos_order_sync_column($column, $order) {
        if ($column === 'petcare_crm_sync') {
            $this->echo_order_sync_badge($order);
        }
    }

    private function echo_order_sync_badge($order) {
        if (!is_object($order)) {
            echo '—';
            return;
        }
        $sync_id = $order->get_meta('_petcare_crm_sync_id', true);
        if ($sync_id) {
            echo '<span style="display:inline-block;padding:2px 8px;border-radius:12px;background:#dcfce7;color:#166534;font-size:11px;font-weight:600;">✓ ' . esc_html($sync_id) . '</span>';
        } else {
            echo '<span style="display:inline-block;padding:2px 8px;border-radius:12px;background:#fef3c7;color:#92400e;font-size:11px;">Chờ đồng bộ</span>';
        }
    }

    public function handle_order_created($order_id, $posted_data = [], $order = null) {
        $this->send_order($order ?: $order_id, 'order.created', 1);
    }

    public function handle_store_api_order($order) {
        $this->send_order($order, 'order.created', 1);
    }

    public function handle_status_changed($order_id, $old_status, $new_status, $order) {
        $this->send_order($order ?: $order_id, 'order.updated', 1);
    }

    public function retry_sync($order_id, $topic, $attempt) {
        $this->send_order($order_id, $topic, (int)$attempt);
    }

    public function register_manual_order_action($actions) {
        $actions['petcare_sync_order'] = __('Đồng bộ lại sang PetCare CRM', 'petcare-lead-capture');
        return $actions;
    }

    public function handle_manual_order_action($order) {
        $this->send_order($order, 'order.updated', 1);
    }

    public function send_order($order_or_id, $topic = 'order.updated', $attempt = 1) {
        if (!function_exists('wc_get_order')) {
            return false;
        }

        $order = is_object($order_or_id) ? $order_or_id : wc_get_order($order_or_id);
        if (!$order) {
            return false;
        }

        $crm_url = defined('PETCARE_CRM_URL')
            ? PETCARE_CRM_URL
            : get_option('petcare_crm_url', 'http://frontend:8080');
        $secret = defined('PETCARE_WC_WEBHOOK_SECRET')
            ? PETCARE_WC_WEBHOOK_SECRET
            : get_option('petcare_wc_webhook_secret', '');
        $enabled = (bool)get_option('petcare_wc_sync_enabled', 1);

        if (!$enabled && !defined('PETCARE_WC_WEBHOOK_SECRET')) {
            return false;
        }
        if (empty($crm_url) || empty($secret)) {
            $order->add_order_note('PetCare CRM: chưa cấu hình URL hoặc WooCommerce webhook secret.');
            return false;
        }

        $payload = $this->build_payload($order);
        $body = wp_json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        $signature = base64_encode(hash_hmac('sha256', $body, $secret, true));
        $delivery_id = function_exists('wp_generate_uuid4')
            ? wp_generate_uuid4()
            : uniqid('petcare-', true);

        $endpoint = rtrim($crm_url, '/') . '/api/method/petcare_crm.api.woocommerce_order_webhook';
        $sslverify = class_exists('PetCare_Lead_Capture')
            ? PetCare_Lead_Capture::should_verify_ssl($crm_url)
            : (strpos($crm_url, 'https://') === 0);

        $response = wp_remote_post($endpoint, [
            'headers' => [
                'Content-Type'                  => 'application/json; charset=utf-8',
                'Accept'                        => 'application/json',
                'X-WC-Webhook-Signature'        => $signature,
                'X-WC-Webhook-Topic'            => sanitize_text_field($topic),
                'X-WC-Webhook-Delivery-ID'      => $delivery_id,
                'X-WC-Webhook-Source'           => home_url('/'),
                'X-PetCare-Integration-Version' => PETCARE_LEAD_VERSION,
            ],
            'body'      => $body,
            'timeout'   => 20,
            'sslverify' => apply_filters('petcare_crm_sslverify', $sslverify),
        ]);

        if (is_wp_error($response)) {
            $this->record_failure($order, $topic, $attempt, $response->get_error_message());
            return false;
        }

        $status_code = (int)wp_remote_retrieve_response_code($response);
        $response_body = json_decode(wp_remote_retrieve_body($response), true);
        if ($status_code < 200 || $status_code >= 300) {
            $error = isset($response_body['message']) && is_string($response_body['message'])
                ? $response_body['message']
                : 'HTTP ' . $status_code;
            $this->record_failure($order, $topic, $attempt, $error, $status_code);
            return false;
        }

        $result = $response_body['message'] ?? [];
        $sync_id = sanitize_text_field($result['sync_id'] ?? 'unknown');
        $opp_id = sanitize_text_field($result['opportunity_id'] ?? '');
        $duplicate = !empty($result['duplicate']) ? ' (delivery trùng, không ghi lặp)' : '';
        $order->update_meta_data('_petcare_crm_sync_id', $sync_id);
        $order->update_meta_data('_petcare_crm_last_delivery_id', $delivery_id);
        $order->update_meta_data('_petcare_crm_last_synced_at', current_time('mysql', true));
        $order->save();
        $order->add_order_note("PetCare CRM: đồng bộ thành công [{$sync_id}]" . ($opp_id ? " → Cơ hội [{$opp_id}]" : '') . "{$duplicate}.");

        if (class_exists('PetCare_Lead_Capture')) {
            PetCare_Lead_Capture::log_sync_event(
                'WooCommerce (' . $topic . ')',
                'Order #' . $order->get_order_number(),
                'Success',
                $status_code,
                $sync_id . ($opp_id ? ' / ' . $opp_id : ''),
                'Đồng bộ đơn hàng thành công'
            );
        }
        do_action('petcare_crm_order_synced', $order->get_id(), $result);
        return true;
    }

    private function record_failure($order, $topic, $attempt, $error, $http_code = 0) {
        $safe_error = sanitize_text_field($error);
        $order->add_order_note("PetCare CRM: lần đồng bộ {$attempt} thất bại - {$safe_error}");

        if (class_exists('PetCare_Lead_Capture')) {
            PetCare_Lead_Capture::log_sync_event(
                'WooCommerce (' . $topic . ')',
                'Order #' . $order->get_order_number(),
                'Failed',
                $http_code,
                '',
                "Lần {$attempt}: {$safe_error}"
            );
        }

        if ($attempt >= self::MAX_ATTEMPTS || !function_exists('as_schedule_single_action')) {
            do_action('petcare_crm_order_sync_failed', $order->get_id(), $safe_error);
            return;
        }

        $next_attempt = $attempt + 1;
        $args = [$order->get_id(), $topic, $next_attempt];
        if (!function_exists('as_has_scheduled_action') || !as_has_scheduled_action(self::RETRY_HOOK, $args, 'petcare-crm')) {
            as_schedule_single_action(
                time() + (60 * $next_attempt),
                self::RETRY_HOOK,
                $args,
                'petcare-crm'
            );
        }
    }

    private function build_payload($order) {
        $line_items = [];
        foreach ($order->get_items() as $item) {
            $product = $item->get_product();
            $line_items[] = [
                'product_id'   => $item->get_product_id(),
                'variation_id' => $item->get_variation_id(),
                'sku'          => $product ? $product->get_sku() : '',
                'name'         => $item->get_name(),
                'quantity'     => $item->get_quantity(),
                'total'        => $item->get_total(),
            ];
        }

        return [
            'id'            => $order->get_id(),
            'number'        => $order->get_order_number(),
            'status'        => $order->get_status(),
            'currency'      => $order->get_currency(),
            'total'         => $order->get_total(),
            'date_created'  => $order->get_date_created() ? $order->get_date_created()->date('c') : null,
            'customer_id'   => $order->get_customer_id(),
            'customer_note' => $order->get_customer_note(),
            'site_url'      => home_url('/'),
            'billing'       => [
                'first_name' => $order->get_billing_first_name(),
                'last_name'  => $order->get_billing_last_name(),
                'email'      => $order->get_billing_email(),
                'phone'      => $order->get_billing_phone(),
            ],
            'line_items' => $line_items,
            'meta_data'  => [
                ['key' => '_petcare_pet_name', 'value' => $order->get_meta('_petcare_pet_name', true)],
                ['key' => '_petcare_pet_species', 'value' => $order->get_meta('_petcare_pet_species', true)],
                ['key' => '_petcare_pet_breed', 'value' => $order->get_meta('_petcare_pet_breed', true)],
            ],
        ];
    }
}
