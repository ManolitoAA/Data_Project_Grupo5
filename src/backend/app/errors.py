from fastapi import HTTPException


def api_error(status_code: int, code: str, message: str) -> HTTPException:
    """Error body shared by every endpoint: {"detail": [{"code", "message"}]}, message in Spanish."""
    return HTTPException(status_code, detail=[{"code": code, "message": message}])
