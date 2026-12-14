class ApiError(Exception):
    """Error que se devuelve al cliente como JSON {code, message} con el estado HTTP indicado."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
