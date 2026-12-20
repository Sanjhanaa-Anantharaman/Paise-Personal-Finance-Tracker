from fastapi import UploadFile

MAX_UPLOAD_SIZE = 5 * 1024 * 1024
CSV_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "application/vnd.ms-excel",
}
UNSUPPORTED_FILE_SIGNATURES = (
    b"PK\x03\x04",
    b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
)


class UploadValidationError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


async def read_csv_upload(file: UploadFile) -> bytes:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise UploadValidationError(
            415,
            "UNSUPPORTED_MEDIA_TYPE",
            "Only CSV files are accepted.",
        )

    content_type = (file.content_type or "").split(";", maxsplit=1)[0].strip().lower()
    if content_type not in CSV_CONTENT_TYPES:
        raise UploadValidationError(
            415,
            "UNSUPPORTED_MEDIA_TYPE",
            "Only CSV files are accepted.",
        )

    content = await file.read(MAX_UPLOAD_SIZE + 1)
    if len(content) > MAX_UPLOAD_SIZE:
        raise UploadValidationError(
            413,
            "FILE_TOO_LARGE",
            "File must be no larger than 5 MB.",
        )
    if not content.strip():
        raise UploadValidationError(400, "EMPTY_FILE", "CSV file is empty.")

    header = content[:1024]
    if (
        b"%PDF-" in header
        or content.startswith(UNSUPPORTED_FILE_SIGNATURES)
        or b"\x00" in content
    ):
        raise UploadValidationError(
            415,
            "UNSUPPORTED_MEDIA_TYPE",
            "Only CSV files are accepted.",
        )

    return content
