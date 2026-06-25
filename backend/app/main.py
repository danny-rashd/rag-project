from fastapi import FastAPI

from app.routers import auth, upload

app = FastAPI(title="DataIntell API")

app.include_router(auth.router)
app.include_router(upload.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
