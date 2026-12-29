from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import database
from alerts import initialize_alerts
from assets import initialize_assets
from traffic_database import initialize_traffic_database


LOCAL_IP = "192.0.2.1"
HOST_IP = "192.0.2.10"
OTHER_IP = "198.51.100.1"
HOST_MAC = "02:00:00:00:00:10"


class DatabaseTestCase(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(database, "DB_PATH", Path(directory) / "test.db"))
        database.initialize_database()
        initialize_traffic_database()
        initialize_assets()
        initialize_alerts()

    def query(self, sql, params=()):
        with closing(database.get_connection()) as connection:
            return connection.execute(sql, params).fetchall()
