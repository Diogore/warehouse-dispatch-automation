"""Optional real browser integration tests: RUN_BROWSER_TESTS=1."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import os
import unittest

from automate import new_driver, process
from dispatch_app import make_server

@unittest.skipUnless(os.getenv("RUN_BROWSER_TESTS")=="1","Browser test is opt-in")
class SeleniumTests(unittest.TestCase):
    def test_end_to_end(self):
        with TemporaryDirectory() as temp:
            server=make_server(Path(temp)/"data.db",0)
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                driver=new_driver()
                try:
                    url=f"http://127.0.0.1:{server.server_port}"
                    self.assertEqual(process(driver,url,"INB-1001").status,"DISPATCHED")
                    self.assertEqual(process(driver,url,"INB-1001").status,"ALREADY_DISPATCHED")
                    self.assertEqual(process(driver,url,"INB-1003").status,"BLOCKED")
                    self.assertEqual(process(driver,url,"INB-9999").status,"NOT_FOUND")
                finally:
                    driver.quit()
            finally:
                server.shutdown()
                server.server_close()
