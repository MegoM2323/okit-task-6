from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse


class Account:
    def __init__(self, login: str):
        self.storage: IAccountDataSource | None = None
        self.login = login
        self.active_session: int | None = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self):
        return self.active_session

    @staticmethod
    def _balance_response(
        response, *, balance_codes=(OperationResponse.SUCCEED,), check_session=True
    ):
        if response.code == OperationResponse.CONNECTION_ERROR:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if response.code == OperationResponse.NOT_LOGGED:
            return OperationResponse.NOT_LOGGED_RESPONSE
        if check_session and response.code == OperationResponse.INCORRECT_SESSION:
            return OperationResponse.INCORRECT_SESSION_RESPONSE
        if response.code == OperationResponse.UNDEFINED_ERROR:
            return response
        if response.code in balance_codes and isinstance(response.body, float):
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def withdraw(self, amount):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = self.storage.withdraw(self.login, self.active_session, amount)
        return self._balance_response(
            response,
            balance_codes=(OperationResponse.SUCCEED, OperationResponse.NO_MONEY),
        )

    def deposit(self, amount):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = self.storage.deposit(self.login, self.active_session, amount)
        return self._balance_response(response, check_session=False)

    def get_balance(self):
        if self.storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if self.active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = self.storage.get_balance(self.login, self.active_session)
        return self._balance_response(response)

    def init_data_storage(self, accounts_data):
        self.storage = accounts_data
