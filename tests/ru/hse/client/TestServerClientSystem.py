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
    def server_for_tests(self):
        server_url = os.getenv("SERVER_URL")
        if server_url:
            yield "external-server"
            return

        project_root = Path(__file__).resolve().parents[4]
        server_dir = project_root / "server"
        jar_path = server_dir / "HomeTask04Java.jar"

        java = which("java")
        if java is None:
            raise RuntimeError("The system tests require Java 17 or later")
        with Popen(
            [java, "-jar", jar_path.name], cwd=server_dir, stdin=PIPE, text=True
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
        assert account.active_session

        self.client.logout(account)

    def test_client_login_success(self):
        # arrange
        login = f"relogin_{uuid4().hex}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        # act
        account = self.client.login(login, "somePassword")

        # assert
        assert account is not None
        assert account.active_session

        self.client.logout(account)
