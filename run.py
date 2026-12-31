import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "backend.app:create_app",
        factory=True,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "7856")),
        proxy_headers=True,
        forwarded_allow_ips="127.0.0.1",
    )
