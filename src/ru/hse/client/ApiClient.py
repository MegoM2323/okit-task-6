# Linux ping uses an absolute path and runs without a shell.
import subprocess  # nosec B404

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url):
        self.connection_uri = url

    def _post(self, path, payload):
        try:
            response = requests.post(
                f"{self.connection_uri}/{path}", json=payload, timeout=10
            )
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except requests.ConnectionError as exc:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(exc))
        except requests.RequestException as exc:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(exc))

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "account/withdraw", {"login": login, "session": session, "amount": balance}
        )

    def deposit(
        self,
        login: str,
        session: int,
        balance: float | None = None,
        *,
        amount: float | None = None,
    ) -> OperationResponse:
        # Keep the interface keyword "balance" and the client's original "amount".
        if (balance is None) == (amount is None):
            raise TypeError("deposit requires exactly one amount")
        value = balance if amount is None else amount
        return self._post(
            "account/deposit", {"login": login, "session": session, "amount": value}
        )

    def get_balance(self, login, session):
        return self._post("account/balance", {"login": login, "session": session})

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("register", {"login": login, "password": password})

    def ping_server(self, host: str):
        # The option terminator protects hosts beginning with a dash.
        return subprocess.Popen(  # nosec B603
            ["/usr/bin/ping", "-c", "1", "-W", "2", "--", host]
        )

    def ping(self, host: str, retry_count: int) -> bool:
        return any(
            self.ping_server(host).wait() == 0 for _ in range(max(1, retry_count))
        )

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("login", {"login": login, "password": password})

    def logout(self, login, active_session):
        return self._post("account/logout", {"login": login, "session": active_session})
