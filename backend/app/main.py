from fastapi import FastAPI

app = FastAPI(title="Assistant touristique Île-de-France", version="0.1.0")


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
