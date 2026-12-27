class KitchenError(Exception):
    code = "KITCHEN_ERROR"
    http_status = 400

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class ValidationFailedError(KitchenError):
    code = "VALIDATION_ERROR"
    http_status = 400


class NotFoundError(KitchenError):
    code = "NOT_FOUND"
    http_status = 404


class PermissionDeniedError(KitchenError):
    code = "PERMISSION_DENIED"
    http_status = 403
