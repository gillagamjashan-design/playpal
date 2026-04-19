from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.routers import auth_router, onboarding_router, dashboard_router, friends_router, hangouts_router

app = FastAPI(title="PlayPal")

# Static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Routers
app.include_router(auth_router.router)
app.include_router(onboarding_router.router)
app.include_router(dashboard_router.router)
app.include_router(friends_router.router)
app.include_router(hangouts_router.router)
