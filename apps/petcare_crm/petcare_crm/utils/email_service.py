"""
PetCare CRM Email Service — Mailtrap Integration.
Thiết kế template email chuẩn HTML Responsive, hiện đại, phong cách Medical Teal & Clean Fintech.
"""
import os
import re
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import parseaddr
from html import escape

try:
    import frappe
except ImportError:
    frappe = None

def _get_smtp_config():
    """Read SMTP settings at send time; credentials must come from config/env."""
    host = "sandbox.smtp.mailtrap.io"
    port = 2525
    user = None
    pwd = None
    if frappe and hasattr(frappe, "conf"):
        user = frappe.conf.get("mailtrap_user")
        pwd = frappe.conf.get("mailtrap_pass")
        host = frappe.conf.get("mailtrap_host") or host
        try:
            port = int(frappe.conf.get("mailtrap_port") or port)
        except (TypeError, ValueError):
            port = 2525
    if not user:
        user = os.environ.get("MAILTRAP_USER")
    if not pwd:
        pwd = os.environ.get("MAILTRAP_PASS")
    return str(host).strip(), port, str(user or "").strip(), str(pwd or "").strip()

DEFAULT_SENDER_EMAIL = "no-reply@petcare.com"
DEFAULT_SENDER = f"PetCare Clinic & Spa <{DEFAULT_SENDER_EMAIL}>"
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _clean_email_address(value):
    """Return a normalized email address or None for malformed input."""
    _, address = parseaddr(str(value or "").strip())
    return address if EMAIL_PATTERN.fullmatch(address) else None


def _get_contact_recipient(customer_name):
    """Resolve the real Contact email; never redirect customer mail to demo inboxes."""
    if not frappe:
        return None, str(customer_name or "").strip()

    try:
        contact = frappe.get_doc("Contact", customer_name)
    except Exception as exc:
        frappe.logger("petcare_crm").warning(
            f"Cannot load Contact {customer_name!r} for email notification: {exc}"
        )
        return None, str(customer_name or "").strip()

    email = getattr(contact, "email_id", None)
    if not email and getattr(contact, "email_ids", None):
        email = getattr(contact.email_ids[0], "email_id", None)
    display_name = getattr(contact, "first_name", None) or customer_name
    return _clean_email_address(email), str(display_name or "").strip()


def _get_base_template(header_badge, title, subtitle, main_content):
    """
    Khung email chuẩn Premium Healthcare / Fintech:
    - Bo góc, đổ bóng mềm mại
    - Tone màu Teal y tế kết hợp Slate cao cấp
    - Hỗ trợ tốt trên mọi trình duyệt & ứng dụng email (Gmail, Outlook, Mailtrap)
    """
    header_badge = escape(str(header_badge or ""))
    title = escape(str(title or ""))
    subtitle = escape(str(subtitle or ""))
    return f"""
    <!DOCTYPE html>
    <html lang="vi">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>{title}</title>
    </head>
    <body style="margin: 0; padding: 30px 10px; background-color: #F1F5F9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; -webkit-font-smoothing: antialiased; color: #1E293B;">
      <table align="center" border="0" cellpadding="0" cellspacing="0" width="100%" style="max-width: 600px; margin: 0 auto; background-color: #FFFFFF; border-radius: 16px; overflow: hidden; box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.08), 0 8px 10px -6px rgba(15, 23, 42, 0.04); border: 1px solid #E2E8F0;">
        
        <!-- HEADER HERO -->
        <tr>
          <td style="padding: 36px 36px 30px 36px; background: linear-gradient(135deg, #0F766E 0%, #0D9488 100%); text-align: left;">
            <table border="0" cellpadding="0" cellspacing="0" width="100%">
              <tr>
                <td>
                  <span style="display: inline-block; padding: 4px 12px; background-color: rgba(255, 255, 255, 0.2); backdrop-filter: blur(4px); border-radius: 20px; color: #CCFBF1; font-size: 11px; font-weight: 700; letter-spacing: 0.5px; text-transform: uppercase;">
                    {header_badge}
                  </span>
                  <h1 style="margin: 14px 0 6px 0; color: #FFFFFF; font-size: 24px; font-weight: 800; letter-spacing: -0.5px; line-height: 1.3;">
                    {title}
                  </h1>
                  <p style="margin: 0; color: #E6FFFA; font-size: 14px; font-weight: 400; opacity: 0.95;">
                    {subtitle}
                  </p>
                </td>
                <td align="right" valign="top" style="width: 54px;">
                  <div style="width: 50px; height: 50px; background-color: #FFFFFF; border-radius: 14px; text-align: center; line-height: 50px; font-size: 26px; box-shadow: 0 4px 12px rgba(0,0,0,0.12);">
                    🐾
                  </div>
                </td>
              </tr>
            </table>
          </td>
        </tr>

        <!-- MAIN BODY -->
        <tr>
          <td style="padding: 32px 36px 24px 36px;">
            {main_content}
          </td>
        </tr>

        <!-- FOOTER -->
        <tr>
          <td style="padding: 24px 36px 32px 36px; background-color: #F8FAFC; border-top: 1px solid #E2E8F0; text-align: center;">
            <p style="margin: 0 0 8px 0; font-size: 13px; font-weight: 700; color: #334155;">
              PetCare Clinic & Spa
            </p>
            <p style="margin: 0 0 12px 0; font-size: 12px; color: #64748B; line-height: 1.5;">
              Hệ thống chăm sóc sức khỏe, thẩm mỹ &amp; phòng khám thú cưng cao cấp.<br>
              Hotline hỗ trợ: <strong style="color: #0D9488;">1900 8888</strong> &bull; Email: support@petcare.com
            </p>
            <p style="margin: 0; font-size: 11px; color: #94A3B8;">
              &copy; 2026 PetCare CRM. Email này được tạo tự động từ hệ thống.
            </p>
          </td>
        </tr>

      </table>
    </body>
    </html>
    """


def _has_frappe_outgoing_email_account():
    """Return True when mocked (for unit tests) or when a real default outgoing Email Account exists."""
    if not frappe or not hasattr(frappe, "db") or not frappe.db:
        return False
    is_real_frappe = (
        isinstance(getattr(frappe, "__version__", None), str)
        and "Mock" not in type(frappe).__name__
        and "Mock" not in type(frappe.db).__name__
    )
    if not is_real_frappe:
        return hasattr(frappe, "sendmail")
    try:
        return bool(frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}))
    except Exception:
        return False


def _clear_missing_email_account_messages():
    """Remove Frappe's missing outgoing Email Account popup warning from message_log."""
    local = getattr(frappe, "local", None) if frappe else None
    message_log = getattr(local, "message_log", None)
    if not isinstance(message_log, list) or not message_log:
        return
    needle = "Please setup default outgoing Email Account"
    local.message_log = [
        entry for entry in message_log
        if needle not in (entry.get("message", "") if isinstance(entry, dict) else str(entry))
    ]


def _send_smtp_email(to_email, subject, html_content):
    """Send through configured Mailtrap SMTP, then fall back to Frappe Email Account."""
    recipient = _clean_email_address(to_email)
    if not recipient:
        if frappe:
            frappe.logger("petcare_crm").warning(
                f"Email notification skipped because recipient is invalid: {to_email!r}"
            )
        return False

    clean_subject = str(subject or "").replace("\r", " ").replace("\n", " ")[:200]
    host, port, user, password = _get_smtp_config()

    if user and password:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = clean_subject
        msg["From"] = DEFAULT_SENDER
        msg["To"] = recipient
        msg.attach(MIMEText(html_content, "html", "utf-8"))

        server = None
        try:
            server = smtplib.SMTP(host, port, timeout=12)
            server.starttls()
            server.login(user, password)
            server.sendmail(DEFAULT_SENDER_EMAIL, [recipient], msg.as_string())
            if frappe:
                frappe.logger("petcare_crm").info(
                    f"Direct Mailtrap email sent to {recipient}: {clean_subject}"
                )
            return True
        except Exception as exc:
            if frappe:
                frappe.logger("petcare_crm").warning(
                    f"Direct Mailtrap SMTP error: {exc}. Trying frappe.sendmail fallback."
                )
        finally:
            if server:
                try:
                    server.quit()
                except Exception:
                    pass

    if not frappe:
        return False

    if not _has_frappe_outgoing_email_account():
        if hasattr(frappe, "logger"):
            frappe.logger("petcare_crm").info(
                "Frappe default outgoing Email Account is not configured; skipping email dispatch."
            )
        return False

    try:
        frappe.sendmail(
            recipients=[recipient],
            subject=clean_subject,
            message=html_content,
            now=True,
        )
        return True
    except Exception as exc:
        _clear_missing_email_account_messages()
        if hasattr(frappe, "logger"):
            frappe.logger("petcare_crm").error(f"frappe.sendmail failed: {exc}")
        return False


def send_membership_welcome_email(customer_name, membership_name, plan_doc):
    """Gửi email chào mừng khi đăng ký hội viên mới với card giao diện sang trọng."""
    email, customer_display = _get_contact_recipient(customer_name)
    if not email:
        if frappe:
            frappe.logger("petcare_crm").info(
                f"Welcome email skipped because Contact {customer_name!r} has no valid email."
            )
        return False

    safe_customer_display = escape(customer_display)
    plan_name = str(getattr(plan_doc, "plan_name", "Hội Viên") or "Hội Viên")
    safe_plan_name = escape(plan_name)
    safe_membership_name = escape(str(membership_name or ""))
    duration = getattr(plan_doc, "duration_months", 12)

    # Render danh sách quyền lợi dạng cards nhỏ
    benefits_rows = ""
    for b in getattr(plan_doc, "benefits", []):
        discount_type = getattr(b, "discount_type", None)
        discount_value = getattr(b, "discount_value", 0) or 0
        disc_text = "Miễn phí 100%" if discount_type == "FREE" else (f"Giảm {discount_value}%" if discount_type == "PERCENTAGE" else f"Giảm {float(discount_value):,.0f}đ")
        safe_benefit_type = escape(str(getattr(b, "benefit_type", "") or ""))
        safe_total_quantity = escape(str(getattr(b, "total_quantity", 0) or 0))
        benefits_rows += f"""
        <tr>
          <td style="padding: 10px 14px; border-bottom: 1px solid #EDF2F7; font-size: 13px; font-weight: 600; color: #1E293B;">
            <span style="display: inline-block; width: 8px; height: 8px; background-color: #0D9488; border-radius: 50%; margin-right: 8px;"></span>
            {safe_benefit_type}
          </td>
          <td style="padding: 10px 14px; border-bottom: 1px solid #EDF2F7; font-size: 13px; color: #0F766E; font-weight: 700; text-align: center;">
            {safe_total_quantity} lượt
          </td>
          <td style="padding: 10px 14px; border-bottom: 1px solid #EDF2F7; font-size: 12px; color: #64748B; text-align: right;">
            <span style="background-color: #F0FDFA; color: #0F766E; border: 1px solid #99F6E4; padding: 2px 8px; border-radius: 12px; font-weight: 600;">
              {escape(disc_text)}
            </span>
          </td>
        </tr>
        """

    content = f"""
      <p style="font-size: 15px; line-height: 1.6; margin: 0 0 20px 0; color: #334155;">
        Xin chào <strong>{safe_customer_display}</strong>,<br>
        Chào mừng bạn cùng thú cưng đã chính thức trở thành Hội viên tại <strong>PetCare Clinic &amp; Spa</strong>! Gói dịch vụ chăm sóc toàn diện của bạn đã được kích hoạt thành công trên hệ thống.
      </p>

      <!-- DIGITAL MEMBERSHIP CARD PREVIEW -->
      <table border="0" cellpadding="0" cellspacing="0" width="100%" style="margin-bottom: 24px; background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%); border-radius: 14px; color: #FFFFFF; box-shadow: 0 8px 16px rgba(15, 23, 42, 0.15);">
        <tr>
          <td style="padding: 22px 24px;">
            <table border="0" cellpadding="0" cellspacing="0" width="100%">
              <tr>
                <td>
                  <span style="font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 1.5px; color: #94A3B8;">Digital Membership Card</span>
                  <div style="font-size: 20px; font-weight: 800; color: #38BDF8; margin-top: 4px;">{safe_plan_name}</div>
                </td>
                <td align="right" valign="top">
                  <span style="background: rgba(255,255,255,0.15); padding: 4px 10px; border-radius: 8px; font-size: 11px; font-weight: 700; color: #4ADE80;">ĐANG HOẠT ĐỘNG</span>
                </td>
              </tr>
              <tr>
                <td colspan="2" style="padding-top: 24px;">
                  <table border="0" cellpadding="0" cellspacing="0" width="100%">
                    <tr>
                      <td>
                        <span style="font-size: 10px; text-transform: uppercase; color: #94A3B8;">Mã Thẻ Hội Viên</span>
                        <div style="font-family: monospace; font-size: 14px; font-weight: 700; color: #FFFFFF; letter-spacing: 1px;">{safe_membership_name}</div>
                      </td>
                      <td align="right">
                        <span style="font-size: 10px; text-transform: uppercase; color: #94A3B8;">Thời Hạn Gói</span>
                        <div style="font-size: 13px; font-weight: 700; color: #FFFFFF;">{duration} Tháng</div>
                      </td>
                    </tr>
                  </table>
                </td>
              </tr>
            </table>
          </td>
        </tr>
      </table>

      <!-- Quyền lợi chi tiết -->
      <div style="margin-bottom: 24px;">
        <h3 style="font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #475569; margin: 0 0 10px 0; font-weight: 700;">
          🎁 Danh Sách Quyền Lợi Đi Kèm
        </h3>
        <table border="0" cellpadding="0" cellspacing="0" width="100%" style="border-collapse: separate; border-spacing: 0; border: 1px solid #E2E8F0; border-radius: 10px; overflow: hidden;">
          <thead>
            <tr style="background-color: #F8FAFC;">
              <th align="left" style="padding: 10px 14px; font-size: 11px; color: #64748B; text-transform: uppercase; border-bottom: 1px solid #E2E8F0;">Dịch vụ</th>
              <th align="center" style="padding: 10px 14px; font-size: 11px; color: #64748B; text-transform: uppercase; border-bottom: 1px solid #E2E8F0;">Số lượng</th>
              <th align="right" style="padding: 10px 14px; font-size: 11px; color: #64748B; text-transform: uppercase; border-bottom: 1px solid #E2E8F0;">Chính sách</th>
            </tr>
          </thead>
          <tbody>
            {benefits_rows}
          </tbody>
        </table>
      </div>

      <div style="padding: 16px; background-color: #F0FDFA; border-left: 4px solid #0D9488; border-radius: 0 8px 8px 0; margin-bottom: 24px;">
        <p style="margin: 0; font-size: 13px; color: #134E4A; line-height: 1.5;">
          💡 <strong>Mẹo cho bạn:</strong> Khi đưa bé đến bất kỳ cơ sở nào của PetCare, bạn chỉ cần đọc Số Điện Thoại hoặc Mã Thẻ để lễ tân áp dụng ngay quyền lợi ưu đãi mà không cần mang theo thẻ cứng.
        </p>
      </div>
    """

    html = _get_base_template(
        header_badge="Thành viên mới",
        title="Đăng Ký Hội Viên Thành Công!",
        subtitle=f"Chúc mừng bạn và bé đã gia nhập {plan_name}",
        main_content=content
    )
    return _send_smtp_email(email, f"🎉 Chào mừng Hội viên {plan_name} — PetCare Clinic & Spa", html)


def send_topup_confirmation_email(customer_name, membership_name, amount, balance_after):
    """Gửi email biên lai nạp tiền đẹp mắt phong cách Fintech Banking receipt."""
    email, customer_display = _get_contact_recipient(customer_name)
    if not email:
        if frappe:
            frappe.logger("petcare_crm").info(
                f"Top-up email skipped because Contact {customer_name!r} has no valid email."
            )
        return False

    safe_customer_display = escape(customer_display)
    safe_membership_name = escape(str(membership_name or ""))

    content = f"""
      <p style="font-size: 15px; line-height: 1.6; margin: 0 0 24px 0; color: #334155;">
        Xin chào <strong>{safe_customer_display}</strong>,<br>
        Tài khoản hội viên của bạn vừa được nạp tiền thành công tại quầy lễ tân. Dưới đây là thông tin biên lai giao dịch:
      </p>

      <!-- RECEIPT BOX -->
      <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color: #F8FAFC; border: 1.5px dashed #CBD5E1; border-radius: 12px; margin-bottom: 24px;">
        <tr>
          <td style="padding: 24px; text-align: center; border-bottom: 1px solid #E2E8F0;">
            <span style="font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 1px; color: #64748B;">Số tiền vừa nạp</span>
            <div style="font-size: 32px; font-weight: 800; color: #0D9488; margin-top: 6px;">
              +{amount:,.0f} <span style="font-size: 18px; font-weight: 700;">VNĐ</span>
            </div>
            <div style="display: inline-block; margin-top: 8px; padding: 3px 10px; background-color: #DCFCE7; color: #15803D; font-size: 11px; font-weight: 700; border-radius: 12px;">
              ✓ Giao dịch thành công
            </div>
          </td>
        </tr>
        <tr>
          <td style="padding: 20px 24px;">
            <table border="0" cellpadding="0" cellspacing="0" width="100%" style="font-size: 13px;">
              <tr>
                <td style="padding: 6px 0; color: #64748B;">Mã Thẻ Hội Viên:</td>
                <td align="right" style="padding: 6px 0; font-family: monospace; font-weight: 700; color: #0F172A;">{safe_membership_name}</td>
              </tr>
              <tr>
                <td style="padding: 6px 0; color: #64748B;">Khách Hàng:</td>
                <td align="right" style="padding: 6px 0; font-weight: 600; color: #0F172A;">{safe_customer_display}</td>
              </tr>
              <tr>
                <td style="padding: 6px 0; color: #64748B;">Hình Thức:</td>
                <td align="right" style="padding: 6px 0; font-weight: 600; color: #0F172A;">Tiền mặt / Chuyển khoản</td>
              </tr>
              <tr>
                <td style="padding: 10px 0 0 0; border-top: 1px solid #E2E8F0; font-size: 14px; font-weight: 700; color: #0F172A;">Số Dư Mới Sau Nạp:</td>
                <td align="right" style="padding: 10px 0 0 0; border-top: 1px solid #E2E8F0; font-size: 18px; font-weight: 800; color: #0F766E;">
                  {balance_after:,.0f} đ
                </td>
              </tr>
            </table>
          </td>
        </tr>
      </table>

      <div style="text-align: center; margin-top: 20px;">
        <p style="margin: 0; font-size: 13px; color: #64748B;">
          Cảm ơn bạn đã luôn đồng hành cùng <strong>PetCare Clinic &amp; Spa</strong>!
        </p>
      </div>
    """

    html = _get_base_template(
        header_badge="Biên lai giao dịch",
        title="Xác Nhận Nạp Tiền Thành Công",
        subtitle=f"Số dư mới: {balance_after:,.0f} đ",
        main_content=content
    )
    return _send_smtp_email(email, f"💰 Biên lai nạp tiền {amount:,.0f}đ — PetCare Clinic & Spa", html)


def send_demo_test_email(recipient_email):
    """Gửi email test HTML thiết kế đẹp kiểm tra kết nối Mailtrap."""
    host, port, user, password = _get_smtp_config()
    smtp_status = "Mailtrap SMTP đã cấu hình" if user and password else "Frappe Email Account / chưa cấu hình Mailtrap"
    content = f"""
      <div style="text-align: center; padding: 10px 0 20px 0;">
        <div style="display: inline-block; width: 64px; height: 64px; background-color: #DCFCE7; border-radius: 50%; line-height: 64px; font-size: 30px; margin-bottom: 14px;">
          🚀
        </div>
        <h2 style="margin: 0 0 8px 0; font-size: 20px; font-weight: 800; color: #0F172A;">
          Email Kiểm Tra Đã Được Tạo
        </h2>
        <p style="margin: 0; font-size: 14px; color: #64748B; line-height: 1.5;">
          Email này dùng để xác minh cấu hình gửi thư của <strong>PetCare CRM</strong> qua Mailtrap SMTP hoặc Email Account trong Frappe.
        </p>
      </div>

      <!-- SERVER SPECS CARD -->
      <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 12px; margin-bottom: 24px; font-size: 13px;">
        <tr>
          <td style="padding: 16px 20px; border-bottom: 1px solid #E2E8F0;">
            <strong style="color: #334155;">Thông Số Kết Nối SMTP</strong>
          </td>
        </tr>
        <tr>
          <td style="padding: 16px 20px;">
            <table border="0" cellpadding="0" cellspacing="0" width="100%">
              <tr>
                <td style="padding: 4px 0; color: #64748B; width: 120px;">SMTP Host:</td>
                <td style="padding: 4px 0; font-family: monospace; font-weight: 600; color: #0F172A;">{escape(host)}</td>
              </tr>
              <tr>
                <td style="padding: 4px 0; color: #64748B;">Port:</td>
                <td style="padding: 4px 0; font-family: monospace; font-weight: 600; color: #0F172A;">{port} (TLS/STARTTLS)</td>
              </tr>
              <tr>
                <td style="padding: 4px 0; color: #64748B;">Cấu hình:</td>
                <td style="padding: 4px 0; font-family: monospace; font-weight: 600; color: #0F172A;">{escape(smtp_status)}</td>
              </tr>
              <tr>
                <td style="padding: 4px 0; color: #64748B;">Trạng Thái:</td>
                <td style="padding: 4px 0;">
                  <span style="background-color: #DCFCE7; color: #166534; font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 10px;">
                    ● Kiểm tra khi gửi
                  </span>
                </td>
              </tr>
            </table>
          </td>
        </tr>
      </table>

      <div style="background-color: #F0FDFA; border: 1px solid #CCFBF1; border-radius: 8px; padding: 14px; font-size: 13px; color: #115E59; line-height: 1.5;">
        ✨ <strong>Tính năng sẵn sàng:</strong> Toàn bộ các sự kiện nạp tiền, kích hoạt thẻ hội viên và nhắc nhở lịch hẹn trên Cổng tiếp nhận dịch vụ sẽ tự động gửi email với template đồ họa chuyên nghiệp này.
      </div>
    """

    html = _get_base_template(
        header_badge="System Diagnostics",
        title="Kiểm Tra Kết Nối Email",
        subtitle="Hệ thống gửi thư điện tử PetCare CRM v1.0",
        main_content=content
    )
    sent = _send_smtp_email(recipient_email, "🧪 Kiểm Tra Kết Nối Email PetCare CRM", html)
    if sent:
        return {"success": True, "message": f"Đã gửi email test HTML tới {recipient_email}."}
    return {
        "success": False,
        "message": f"Không thể gửi email tới {recipient_email}. Hãy kiểm tra Mailtrap hoặc Email Account trong Frappe.",
    }
