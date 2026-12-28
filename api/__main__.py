"""Launch the local API from the project root with python -m api."""

import uvicorn


if __name__ == "__main__":
    # Do not record URL paths or query parameters supplied by clients.
    uvicorn.run("api.app:app", host="127.0.0.1", port=8000, access_log=False)
