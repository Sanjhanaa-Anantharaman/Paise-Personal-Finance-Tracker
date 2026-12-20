from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

from app.utils.file_validation import UploadValidationError
from app.utils.logger import logger

HTTP_ERRORS = {
    400: ("INVALID_REQUEST", "The request is invalid."),
    401: ("UNAUTHENTICATED", "Authentication is required or credentials are invalid."),
    403: ("FORBIDDEN", "You do not have permission to access this resource."),
    404: ("NOT_FOUND", "The requested resource was not found."),
    405: ("METHOD_NOT_ALLOWED", "The requested method is not allowed."),
    409: ("CONFLICT", "The request conflicts with an existing resource."),
    413: ("FILE_TOO_LARGE", "The uploaded file exceeds the allowed size."),
    415: ("UNSUPPORTED_MEDIA_TYPE", "The uploaded file type is not supported."),
    429: ("TOO_MANY_REQUESTS", "Too many attempts. Please try again later."),
}
INTERNAL_ERROR = ("INTERNAL_SERVER_ERROR", "An unexpected error occurred.")


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {"code": code, "message": message},
        },
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    status_code = 400 if exc.status_code == 422 else exc.status_code
    if status_code == 403 and exc.detail == "CSRF validation failed":
        code, message = ("CSRF_FAILED", "Request verification failed.")
    elif status_code >= 500:
        code, message = INTERNAL_ERROR
    else:
        code, message = HTTP_ERRORS.get(
            status_code,
            ("HTTP_ERROR", "The request could not be completed."),
        )
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {"code": code, "message": message},
        },
        headers=exc.headers,
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    return error_response(400, "INVALID_REQUEST", "Request validation failed.")


async def upload_validation_exception_handler(
    request: Request,
    exc: UploadValidationError,
) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message)


async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    route = request.scope.get("route")
    logger.error(
        "Unhandled application error",
        extra={
            "event": "application.error",
            "exception_type": type(exc).__name__,
            "method": request.method,
            "route": getattr(route, "path", "unknown"),
        },
    )
    code, message = INTERNAL_ERROR
    return error_response(500, code, message)
