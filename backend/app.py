#TODO, add password authentication for update user route

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.openapi.utils import get_openapi

import routes_auth
import routes_messaging
from config import settings

#CREDITS:
#https://www.mongodb.com/docs/languages/python/pymongo-driver/current/integrations/fastapi-integration/
#https://github.com/rajasami156/User-Authentication-with-FastAPI-and-MongoDB
#https://github.com/TAbhishek-Shukla/fastapi-mongo-auth

#UPDATE TO READ FROM ACTUAL ENV FILE USING DOTENV

app = FastAPI(
    title="Login and Account Creation API",
    summary="A sample application showing how to use FastAPI to add a ReST API to a MongoDB collection.",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

# Admin-only docs (only registered when enable_docs is on)
if settings.enable_docs:
    @app.get(
        "/openapi.json",
        include_in_schema=False,
        dependencies=[Depends(routes_auth.require_admin_cookie)],
    )
    async def openapi():
        return get_openapi(title=app.title, version=app.version, routes=app.routes)

    @app.get(
        "/docs",
        include_in_schema=False,
        dependencies=[Depends(routes_auth.require_admin_cookie)],
    )
    async def docs():
        return get_swagger_ui_html(
            openapi_url="/openapi.json",
            title=f"{app.title} - Docs",
        )

app.include_router(routes_auth.router, prefix="/auth", tags=["auth"])
app.include_router(routes_messaging.router, prefix="/messaging", tags=["messaging"])


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
