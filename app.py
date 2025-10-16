from typing import Any, AsyncGenerator, Dict, List

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from database import getConnectionInfo


class CreateUserPayload(BaseModel):
    name: str
    username: str
    passwordHash: str


class ValidateLoginPayload(BaseModel):
    username: str
    passwordHash: str


async def appLifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    dbPool = AsyncConnectionPool(conninfo=getConnectionInfo(), min_size=10, max_size=30)
    app.state.dbPool = dbPool
    try:
        yield
    finally:
        await dbPool.close()


async def getDbConnection(request: Request) -> AsyncGenerator[AsyncConnection, None]:
    dbPool: AsyncConnectionPool = request.app.state.dbPool
    async with dbPool.connection() as dbConnection:
        try:
            yield dbConnection
            if not dbConnection.autocommit:
                await dbConnection.commit()
        except Exception:
            if not dbConnection.autocommit:
                await dbConnection.rollback()
            raise


app = FastAPI(lifespan=appLifespan)


@app.get("/get-sites")
async def getSites(
    dbConnection: AsyncConnection = Depends(getDbConnection),
) -> List[Dict[str, Any]]:
    async with dbConnection.cursor() as dbCursor:
        await dbCursor.execute("SELECT name, lat, lon FROM site ORDER BY name;")
        siteRows = await dbCursor.fetchall()
    return [
        {"name": row[0], "lat": row[1], "lon": row[2]}
        for row in siteRows
    ]


@app.get("/get-site-information")
async def getSiteInformation(
    siteId: str,
    dbConnection: AsyncConnection = Depends(getDbConnection),
) -> Dict[str, List[Any]]:
    async with dbConnection.cursor() as dbCursor:
        await dbCursor.execute(
            """
            SELECT ro.value
            FROM rating_option ro
            JOIN site_rating_option sro ON sro.rating_option_id = ro.id
            WHERE sro.site_id = %s
            ORDER BY ro.value;
            """,
            (siteId,),
        )
        ratingRows = await dbCursor.fetchall()
        await dbCursor.execute(
            """
            SELECT co.value
            FROM checkbox_option co
            JOIN site_checkbox_option sco ON sco.checkbox_option_id = co.id
            WHERE sco.site_id = %s
            ORDER BY co.value;
            """,
            (siteId,),
        )
        checkboxRows = await dbCursor.fetchall()
    return {
        "ratingOptions": [row[0] for row in ratingRows],
        "checkboxOptions": [row[0] for row in checkboxRows],
    }


@app.post("/create-report")
async def createReportPlaceholder() -> Dict[str, Any]:
    raise HTTPException(status_code=501, detail="Report creation is not implemented yet.")


@app.post("/create-user")
async def createUser(
    payload: CreateUserPayload,
    dbConnection: AsyncConnection = Depends(getDbConnection),
) -> Dict[str, Any]:
    async with dbConnection.cursor() as dbCursor:
        await dbCursor.execute(
            """
            INSERT INTO "user" (name, username, password_hash)
            VALUES (%s, %s, %s)
            RETURNING id, created_at, is_admin;
            """,
            (payload.name, payload.username, payload.passwordHash),
        )
        userRow = await dbCursor.fetchone()
    if userRow is None:
        raise HTTPException(status_code=500, detail="Failed to create user.")
    return {
        "id": str(userRow[0]),
        "createdAt": userRow[1].isoformat() if userRow[1] is not None else None,
        "isAdmin": userRow[2],
    }


@app.post("/validate-login")
async def validateLogin(
    payload: ValidateLoginPayload,
    dbConnection: AsyncConnection = Depends(getDbConnection),
) -> Dict[str, Any]:
    async with dbConnection.cursor() as dbCursor:
        await dbCursor.execute(
            """
            SELECT id, password_hash, is_admin
            FROM "user"
            WHERE username = %s;
            """,
            (payload.username,),
        )
        userRow = await dbCursor.fetchone()
    if userRow is None or userRow[1] != payload.passwordHash:
        raise HTTPException(status_code=401, detail="Invalid username or password hash.")
    return {
        "id": str(userRow[0]),
        "isAdmin": userRow[2],
    }
