from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import urlopen
from urllib.parse import urlencode
import unittest

from dispatch_app import Warehouse, make_server
from automate import read_references, local_url

class WarehouseTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)

    def test_business_states_and_idempotency(self):
        db=Warehouse(self.path/"warehouse.db")
        self.assertEqual(db.dispatch("INB-1001"),"DISPATCHED")
        self.assertEqual(db.dispatch("INB-1001"),"ALREADY_DISPATCHED")
        self.assertEqual(db.dispatch("INB-1003"),"BLOCKED")
        self.assertEqual(db.dispatch("INB-9999"),"NOT_FOUND")
        self.assertIsNotNone(db.find("INB-1001")["dispatched_at"])
        self.assertEqual(Warehouse(self.path/"warehouse.db").find("INB-1001")["status"],"DISPATCHED")

    def test_http_flow(self):
        server=make_server(self.path/"http.db",0)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url=f"http://127.0.0.1:{server.server_port}"
        with urlopen(url+"/?reference=INB-1002") as response:
            self.assertIn('data-status="READY"',response.read().decode())
        with urlopen(url+"/dispatch",data=urlencode({"reference":"INB-1002"}).encode()) as response:
            self.assertIn('data-code="DISPATCHED"',response.read().decode())
        with urlopen(url+"/dispatch",data=urlencode({"reference":"INB-1002"}).encode()) as response:
            self.assertIn('data-code="ALREADY_DISPATCHED"',response.read().decode())

    def test_csv_and_local_url_validation(self):
        file=self.path/"input.csv"
        file.write_text("reference\nINB-1001\ninb-1001\nINB-1002\n")
        self.assertEqual(read_references(file),["INB-1001","INB-1002"])
        file.write_text("reference\nINVALID\n")
        with self.assertRaises(ValueError):
            read_references(file)
        self.assertEqual(local_url("http://127.0.0.1:8765"),"http://127.0.0.1:8765/")
        with self.assertRaises(ValueError):
            local_url("https://example.org")
