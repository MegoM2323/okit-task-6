from collections import deque
from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse as R


class AccountManager:
    def __init__(
        self, serv: IAuthorizationSource, server_accounts_data: IAccountDataSource
    ):
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def init(self, auth_source: IAuthorizationSource, data_source: IAccountDataSource):
        if hasattr(self, "server_auth_data"):
            raise OperationException(R(R.ALREADY_INITIATED))
        if not auth_source or not data_source:
            raise OperationException(R(R.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def register(self, login: str, password: str) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self.register_exception(OperationException(R(R.NULL_ARGUMENT)))
            return None
        with self.accounts_lock:
            if login in self.active_accounts:
                self.register_exception(OperationException(R(R.ALREADY_INITIATED)))
                return None
            response = self.call_register(login, encoded)
            if response.code == R.ALREADY_INITIATED:
                response = R(R.INCORRECT_RESPONSE, response)
            return self._record_account(login, response)

    def login(self, login: str, password: str) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self.register_exception(OperationException(R(R.NULL_ARGUMENT)))
            return None
        with self.accounts_lock:
            active = self.active_accounts.get(login)
            if active is not None:
                self.register_exception(
                    OperationException(R(R.ALREADY_LOGGED, active.active_session))
                )
                return None
            return self._record_account(login, self.call_login(login, encoded))

    def _record_account(self, login: str, response: R) -> Account | None:
        if response.code == R.SUCCEED:
            self.active_accounts[login] = response.body
            return response.body
        self.register_exception(OperationException(response))
        return None

    def _account_response(self, login, response, allowed_errors):
        if response.code == R.SUCCEED and isinstance(response.body, int):
            account = Account(login)
            account.active_session = response.body
            account.init_data_storage(self.server_accounts_data)
            return R(R.SUCCEED, account)
        if response.code in allowed_errors:
            return response
        return R(R.INCORRECT_RESPONSE, response)

    def call_register(self, login: str, password: str) -> R:
        response = self.server_auth_data.register(login, password)
        return self._account_response(
            login,
            response,
            (R.CONNECTION_ERROR, R.UNDEFINED_ERROR, R.ALREADY_INITIATED),
        )

    def call_login(self, login: str, password: str) -> R:
        response = self.server_auth_data.login(login, password)
        return self._account_response(
            login,
            response,
            (
                R.CONNECTION_ERROR,
                R.UNDEFINED_ERROR,
                R.NO_USER_INCORRECT_PASSWORD,
                R.ALREADY_LOGGED,
            ),
        )

    def call_logout(self, account: Account) -> R:
        session = account.get_active_session()
        if session is None:
            return R(R.NOT_LOGGED)
        response = self.server_auth_data.logout(account.get_login(), session)
        if response.code in (
            R.SUCCEED,
            R.CONNECTION_ERROR,
            R.UNDEFINED_ERROR,
            R.NOT_LOGGED,
            R.INCORRECT_SESSION,
        ):
            return response
        return R(R.INCORRECT_RESPONSE, response)

    def logout(self, account: Account) -> bool:
        if not account or not account.get_login():
            self.register_exception(OperationException(R(R.NULL_ARGUMENT)))
            return False
        with self.accounts_lock:
            login = account.get_login()
            active = self.active_accounts.get(login)
            if active is None:
                self.register_exception(OperationException(R(R.NOT_LOGGED)))
                return False
            response = self.call_logout(active)
            if response.code == R.SUCCEED:
                del self.active_accounts[login]
                return True
            self.register_exception(OperationException(response))
            return False

    def register_exception(self, exception: OperationException):
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)
