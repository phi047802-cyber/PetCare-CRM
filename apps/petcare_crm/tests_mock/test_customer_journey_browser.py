"""Browser smoke test for the Frappe customer journey, with API responses mocked.

Run separately: python apps/petcare_crm/tests_mock/test_customer_journey_browser.py
Requires Playwright and its Chromium browser. This is not a live Frappe test.
"""
import functools
import http.server
import json
import threading
import unittest
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright is not installed in this environment")
class JourneyBrowserTest(unittest.TestCase):
    def test_customer_switch_and_interaction(self):
        root = Path(__file__).resolve().parents[1] / "petcare_crm" / "www"
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        saved = []
        appointments = []
        walk_ins = []
        benefit_requests = []
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                page = browser.new_page()
                page.add_init_script("window.lucide = {createIcons: () => {}}")

                def route_request(route):
                    request = route.request
                    if "/api/method/" not in request.url:
                        route.abort()
                        return
                    method = request.url.split("/api/method/petcare_crm.api.")[-1].split("?")[0]
                    if method == "get_portal_overview":
                        result = {"contacts": [
                            {"name": "C1", "first_name": "Linh", "phone": "0900000001"},
                            {"name": "C2", "first_name": "An", "phone": "", "mobile_no": "+84 900 000 002"},
                        ] + [{"name": f"C{i}", "first_name": f"Khách mẫu {i}", "phone": f"090000{i:04d}"} for i in range(3, 16)], "pets": [{"pet_id": "P2", "customer_id": "C2", "pet_name": "Milo", "species": "Dog"}], "service_visits": [], "recommendations": []}
                    elif method == "get_available_plans":
                        result = []
                    elif method == "get_customer_360":
                        contact = "C2" if "contact_id=C2" in request.url else "C1"
                        result = {"memberships": [], "service_visits": [], "recommendations": [],
                                  "communications": [{"content": f"Ghi chú {contact} <img src=x onerror=alert(1)>",
                                                      "communication_medium": "Phone"}]}
                    elif method == "add_customer_interaction":
                        saved.append(request.post_data_json)
                        result = {"status": "success"}
                    elif method == "get_service_catalog":
                        result = [{"name": "SRV-GROOM", "service_name": "Grooming Toàn Diện", "standard_price": 100000}]
                    elif method == "get_appointments":
                        result = {"success": True, "appointments": []}
                    elif method == "create_appointment":
                        appointments.append(request.post_data_json)
                        result = {"success": True, "appointment_id": "APT-TEST"}
                    elif method == "check_in_walk_in":
                        walk_ins.append(request.post_data_json)
                        result = {"success": True, "appointment_id": "APT-WALK-IN", "service_visit": "VISIT-TEST"}
                    elif method == "suggest_best_benefit":
                        benefit_requests.append(request.post_data_json)
                        result = {"best_option": None}
                    else:
                        result = {}
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({"message": result}))

                page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(f"http://127.0.0.1:{server.server_port}/frontend.html") else route_request(route))
                page.goto(f"http://127.0.0.1:{server.server_port}/frontend.html")
                page.wait_for_function("document.querySelector('#customer-journey').textContent.includes('Ghi chú C1')")
                self.assertEqual(benefit_requests, [], "Do not query benefits before Frappe data is ready")
                page.locator('#customer-picker-toggle').click()
                self.assertEqual(page.locator('#customer-picker-results button').count(), 8)
                self.assertIn('15', page.locator('#customer-picker-status').inner_text())
                page.locator('#customer-picker-search').fill('khach mau 14')
                self.assertEqual(page.locator('#customer-picker-results button').count(), 1)
                page.locator('#customer-picker-search').press('Enter')
                self.assertEqual(page.locator('#customer-picker-name').inner_text(), 'Khách mẫu 14')
                page.locator('#customer-picker-toggle').click()
                page.locator('#customer-picker-search').fill('Milo')
                page.locator('#customer-picker-search').press('Enter')
                self.assertEqual(page.locator('#customer-picker-name').inner_text(), 'An')
                page.locator('#customer-picker-toggle').click()
                page.locator('#customer-picker-search').fill('999999999999')
                self.assertEqual(page.locator('#customer-picker-results button').count(), 0)
                page.locator('#customer-picker-search').press('Escape')
                self.assertEqual(page.locator('#customer-picker-toggle').get_attribute('aria-expanded'), 'false')
                self.assertEqual(page.locator("#customer-journey img").count(), 0)
                page.evaluate("selectCustomer('C2')")
                page.wait_for_function("document.querySelector('#customer-journey').textContent.includes('Ghi chú C2')")
                self.assertEqual(page.get_by_role("link", name="Gọi điện").get_attribute("href"), "tel:+84900000002")
                self.assertEqual(page.get_by_role("link", name="Mở Zalo").get_attribute("href"), "https://zalo.me/0900000002")
                page.evaluate("appState.customers.find(c => c.id === 'C2').phone = 'abc<script>'; renderCustomerView()")
                self.assertEqual(page.get_by_role("link", name="Gọi điện").count(), 0)
                self.assertEqual(page.get_by_role("link", name="Mở Zalo").count(), 0)
                self.assertIn("chưa hợp lệ", page.locator("#customer-profile-strip").inner_text())
                page.evaluate("appState.customers.find(c => c.id === 'C2').phone = ''; renderCustomerView()")
                self.assertIn("Chưa có số điện thoại", page.locator("#customer-profile-strip").inner_text())
                page.evaluate("appState.customers.find(c => c.id === 'C2').phone = '+84 900 000 002'; renderCustomerView()")
                page.locator("#customer-interaction-note").fill("Đã gọi, khách sẽ đặt lịch")
                page.locator("#customer-interaction-form button[type=submit]").click()
                page.wait_for_function("document.querySelector('#toast-message').textContent.includes('Đã lưu')")
                self.assertEqual(saved[0]["contact_id"], "C2")
                self.assertEqual(saved[0]["content"], "Đã gọi, khách sẽ đặt lịch")
                page.evaluate("openModal('modal-new-appointment')")
                page.select_option("#apt-customer", "C2")
                page.fill("#apt-date", "2026-12-10")
                page.fill("#apt-time", "10:00")
                page.evaluate("submitNewAppointment({preventDefault() {}})")
                page.wait_for_function("document.querySelector('#toast-message').textContent.includes('Đã đặt lịch')")
                self.assertEqual(appointments[0]["service"], "SRV-GROOM")
                self.assertEqual(appointments[0]["service_type"], "Grooming")
                self.assertEqual(appointments[0]["pet"], "P2")
                page.evaluate("selectCustomer('C2'); switchTab('pos')")
                page.locator("#pos-checkout-button").click()
                page.wait_for_function("document.querySelector('#toast-message').textContent.includes('Đã tiếp nhận')")
                self.assertEqual(walk_ins[0]["customer"], "C2")
                self.assertEqual(walk_ins[0]["pet"], "P2")
                self.assertEqual(walk_ins[0]["service"], "SRV-GROOM")
                self.assertTrue(walk_ins[0]["request_key"])
                guest = browser.new_page()
                guest.add_init_script("window.lucide = {createIcons: () => {}}")
                def guest_route(route):
                    url = route.request.url
                    if url.startswith(f"http://127.0.0.1:{server.server_port}/frontend.html"):
                        route.continue_()
                    elif "/api/method/" in url:
                        route.fulfill(status=403, content_type="application/json", body="{}")
                    else:
                        route.abort()
                guest.route("**/*", guest_route)
                guest.goto(f"http://127.0.0.1:{server.server_port}/frontend.html")
                guest.wait_for_selector('#customer-profile-strip a[href="/login?redirect-to=%2F"]')
                self.assertIn("Đăng nhập", guest.locator("#customer-profile-strip").inner_text())
                self.assertTrue(guest.locator("#customer-journey-section").is_hidden())
                self.assertTrue(guest.locator("#pulse-stats").is_hidden())
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
