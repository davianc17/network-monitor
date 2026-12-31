from unittest.mock import patch

from fastapi.testclient import TestClient

from alerts import create_alert
from api import app
from assets import label_asset, update_assets
from capture import TrafficStats
from database import save_scan
from device import Device
from models import PingResult
from repository import get_asset
from traffic_database import save_traffic_capture

from db_support import DatabaseTestCase, HOST_IP, HOST_MAC, LOCAL_IP


class ApiTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.client = self.enterContext(TestClient(app))
        device = Device(HOST_IP, HOST_MAC, hostname="synthetic-host", arp_observed=True)
        self.scan_id = save_scan(LOCAL_IP, 1, [PingResult(HOST_IP, True, 3)], [device])
        update_assets([device], LOCAL_IP, self.scan_id)
        self.asset_id, = self.query("SELECT id FROM assets")[0]
        stats = TrafficStats(duration=30, packets=2, total_bytes=150, outbound_bytes=100)
        stats.protocols["TCP"] = 2
        stats.flows[(LOCAL_IP, HOST_IP, 12345, 443, "TCP")] = 150
        self.capture_id = save_traffic_capture(LOCAL_IP, stats)

    def test_health_and_overview(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/api/health").json()["status"], "healthy")
        overview = self.client.get("/api/overview").json()
        self.assertEqual((overview["total_scans"], overview["total_captures"]), (1, 1))
        with patch("api.fetch_one", side_effect=OSError("synthetic DB unavailable")):
            with self.assertLogs("api", "ERROR"):
                response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "Database unavailable.")

    def test_scan_and_capture_resources(self):
        scan = f"/api/scans/{self.scan_id}"
        capture = f"/api/traffic/{self.capture_id}"
        self.assertEqual(self.client.get("/api/scans").json()[0]["id"], self.scan_id)
        self.assertEqual(self.client.get(scan).json()["responsive_hosts"], 1)
        self.assertEqual(self.client.get(f"{scan}/devices").json()[0]["hostname"], "synthetic-host")
        self.assertEqual(self.client.get("/api/traffic").json()[0]["id"], self.capture_id)
        self.assertEqual(self.client.get(capture).json()["packets"], 2)
        self.assertEqual(self.client.get(f"{capture}/protocols").json()[0]["packets"], 2)
        self.assertEqual(self.client.get(f"{capture}/flows").json()[0]["total_bytes"], 150)

    def test_label_update_validates_and_persists(self):
        url = f"/api/assets/{self.asset_id}"
        self.assertEqual(self.client.get("/api/assets").json()[0]["id"], self.asset_id)
        self.assertEqual(self.client.get(url).json()["current_ip"], HOST_IP)
        response = self.client.patch(f"{url}/label", json={"label": " Lab device "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(url).json()["custom_label"], "Lab device")
        self.assertEqual(self.client.patch(f"{url}/label", json={"label": " "}).status_code, 422)
        self.assertEqual(self.client.patch("/api/assets/404/label", json={"label": "Missing"}).status_code, 404)

    def test_label_response_is_the_row_written_by_this_request(self):
        def competing_update(asset_id):
            label_asset(asset_id, "Other request")
            return get_asset(asset_id)

        url = f"/api/assets/{self.asset_id}/label"
        with patch("api.get_asset", side_effect=competing_update):
            response = self.client.patch(url, json={"label": "This request"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["custom_label"], "This request")

    def test_alert_filters_and_acknowledgement(self):
        create_alert("TEST_ACTIVE", "info", LOCAL_IP, "Synthetic", scan_id=self.scan_id)
        passive = create_alert("TEST_PASSIVE", "low", LOCAL_IP, "Synthetic", capture_id=self.capture_id)
        response = self.client.get("/api/alerts", params={"status": "open", "source": "passive", "severity": "low"})
        self.assertEqual([alert["id"] for alert in response.json()], [passive])
        url = f"/api/alerts/{passive}"
        self.assertIsNone(self.client.get(url).json()["acknowledged_at"])
        first = self.client.patch(f"{url}/acknowledge")
        second = self.client.patch(f"{url}/acknowledge")
        self.assertEqual((first.status_code, second.status_code), (200, 200))
        self.assertIsNotNone(first.json()["acknowledged_at"])
        self.assertEqual(first.json()["acknowledged_at"], second.json()["acknowledged_at"])

    def test_missing_resources_and_invalid_query_return_client_errors(self):
        for path in (
            "/api/assets/404", "/api/scans/404", "/api/scans/404/devices",
            "/api/traffic/404", "/api/traffic/404/protocols", "/api/traffic/404/flows",
            "/api/alerts/404",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.patch("/api/alerts/404/acknowledge").status_code, 404)
        for path in ("/api/scans?limit=0", "/api/traffic?limit=501", "/api/alerts?source=invalid"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 422)

    def test_out_of_range_sqlite_ids_return_existing_not_found_responses(self):
        for resource_id in (-(2**63) - 1, 2**63, 2**64 + self.asset_id):
            for method, url, kwargs in (
                ("GET", f"/api/assets/{resource_id}", {}),
                ("PATCH", f"/api/assets/{resource_id}/label", {"json": {"label": "Missing"}}),
                ("GET", f"/api/scans/{resource_id}", {}),
                ("GET", f"/api/scans/{resource_id}/devices", {}),
                ("GET", f"/api/traffic/{resource_id}", {}),
                ("GET", f"/api/traffic/{resource_id}/protocols", {}),
                ("GET", f"/api/traffic/{resource_id}/flows", {}),
                ("GET", f"/api/alerts/{resource_id}", {}),
                ("PATCH", f"/api/alerts/{resource_id}/acknowledge", {}),
            ):
                with self.subTest(method=method, url=url):
                    self.assertEqual(self.client.request(method, url, **kwargs).status_code, 404)
