"""Backend server entrypoint script for local development.

Allows running with:
    python backend/main.py
or:
    uvicorn backend.main:app --reload
"""

import uvicorn
from backend.app.main import app

if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)

