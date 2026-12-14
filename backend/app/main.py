from fastapi import FastAPI

from app.api import salud

app = FastAPI(title="Percha")
app.include_router(salud.router, prefix="/api")
