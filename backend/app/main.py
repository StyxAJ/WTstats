from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import battles, planes


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fine for a project this size. Swap in Alembic migrations once the
    # schema starts changing against a real Postgres deployment.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="WarLog",
    description=(
        "War Thunder aircraft reference. Look up a plane and see which "
        "aircraft it can realistically face in Air Realistic Battles, based "
        "on the standard +/-1.0 battle-rating bracket."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# Open during development so the Next.js frontend can call the API from
# localhost. Restrict to the deployed origin before this goes public.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(planes.router)
app.include_router(battles.router)


@app.get("/", tags=["meta"])
def home():
    return {"message": "WarLog is running", "docs": "/docs"}
