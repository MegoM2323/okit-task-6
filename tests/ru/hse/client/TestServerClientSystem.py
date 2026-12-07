import os
import time
import requests
import pytest
from shutil import which
from subprocess import PIPE, Popen, TimeoutExpired
from pathlib import Path
from uuid import uuid4

from ru.hse.client.Client import Client


def _wait_for_server(timeout_s: float = 12.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            response = requests.get("http://127.0.0.1:7000/", timeout=0.5)
            if response.status_code == 200 and "Server is online" in response.text:
                return
        except requests.ConnectionError:
            pass
        time.sleep(0.1)
    raise RuntimeError(f"The Java server did not become ready within {timeout_s}s")


class TestServerClientSystem:
    @pytest.fixture(scope="module", autouse=True)
    def server_for_tests(self, tmp_path_factory):
        server_url = os.getenv("SERVER_URL")
        if server_url:
            yield "external-server"
            return

        project_root = Path(__file__).resolve().parents[4]
        jar_path = project_root / "server" / "HomeTask04Java.jar"
        database_dir = tmp_path_factory.mktemp("java-server")

        java = which("java")
        if java is None:
            raise RuntimeError("The system tests require Java 17 or later")
        with Popen(
            [java, "-jar", str(jar_path)], cwd=database_dir, stdin=PIPE, text=True
        ) as process:
            try:
                _wait_for_server()
                yield "local-server"
            finally:
                try:
                    process.communicate("stop\n", timeout=5)
                except TimeoutExpired:
                    process.kill()
                    process.wait()

    def setup_method(self):
        self.client = Client(os.getenv("SERVER_URL", "http://localhost:7000"), None)

    def test_client_register_success(self):
        # arrange
        login = f"register_{uuid4().hex}"

        # act
        account = self.client.register(login, "somePassword")

        # assert
        assert account is not None
        assert type(account.active_session) is int
        assert self.client.logout(account) is True

    def test_client_login_success(self):
        # arrange
        login = f"relogin_{uuid4().hex}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        # act
        account = self.client.login(login, "somePassword")

        # assert
        assert account is not None
        assert type(account.active_session) is int
        assert self.client.logout(account) is True
