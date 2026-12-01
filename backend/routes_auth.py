import os

from fastapi import APIRouter, FastAPI, Body, HTTPException, status
from fastapi.responses import Response

from bson import ObjectId
from pymongo import AsyncMongoClient
from pymongo import ReturnDocument

from security import hash_password, verify_password
from schemas import UserModel, UpdateUserModel, UserCollection


from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from fastapi import Request, Response
from fastapi.responses import HTMLResponse

from schemas import UserModel, UserLogin, UserOut, UserCreate
from security import hash_password, verify_password
from jwt import create_access_token
from config import settings

router = APIRouter()
security = HTTPBearer()


client = AsyncMongoClient(settings.mongodb_url)
db = client.SocialMedia
user_collection = db.get_collection("Users")

@router.get("/me")
async def read_users_me(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        email: str = payload.get("sub")
        user_id = payload.get("id")
        if email is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return {"id": user_id, "email": email}
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def require_admin(auth = Depends(read_users_me)):
    db_user = await user_collection.find_one({"_id": ObjectId(auth["id"])})
    if not db_user or not db_user.get("is_admin", False):
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return db_user


async def require_admin_cookie(request: Request):
    token = request.cookies.get("admin_token")
    if not token:
        raise HTTPException(status_code=401, detail="Admin login required")
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    db_user = await user_collection.find_one({"_id": ObjectId(payload.get("id"))})
    if not db_user or not db_user.get("is_admin", False):
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return db_user


@router.post("/admin-login")
async def admin_login(user: UserLogin, response: Response):
    db_user = await user_collection.find_one({"email": user.email})
    if (not db_user or not verify_password(user.password, db_user["password"])
            or not db_user.get("is_admin", False)):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token({"sub": db_user["email"], "id": str(db_user["_id"])})
    response.set_cookie("admin_token", token, httponly=True, secure=True,
                        samesite="strict", max_age=3600)
    return {"ok": True}


@router.get("/admin-login", include_in_schema=False)
async def admin_login_page():
    return HTMLResponse("""
    <form id="f">
      <input id="e" type="email" placeholder="email" required>
      <input id="p" type="password" placeholder="password" required>
      <button>Log in</button>
    </form>
    <script>
      f.onsubmit = async (ev) => {
        ev.preventDefault();
        const r = await fetch("/auth/admin-login", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({email: e.value, password: p.value})
        });
        if (r.ok) location = "/docs"; else alert("Login failed");
      };
    </script>""")




#add a route to create a new user record in the database
@router.post(
    "/register/",
    response_description="Add new user",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    response_model_by_alias=False,
)

#Changed from UserModel to UserCreate because model uses hashed/encryption may exceed character limit
async def create_user(user: UserCreate = Body(...)):
    """
    Insert a new user record.

    A unique `id` will be created and provided in the response.
    new_user = user.model_dump(by_alias=True, exclude=["id"])
    result = await user_collection.insert_one(new_user)
    new_user["_id"] = result.inserted_id
    """
    existing_user = await user_collection.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed_password = hash_password(user.password)
    result = await user_collection.insert_one(
        {
            "user_name": user.user_name,
            "email": user.email,
            "password": hashed_password,
            "is_admin": False,
        }
    )
    return UserOut(id=str(result.inserted_id), user_name=user.user_name, email=user.email)
#LOGIN
@router.post(
    "/login/",
    response_description="Login user",
)
async def login(user: UserLogin):
    db_user = await user_collection.find_one({"email": user.email})
    if not db_user or not verify_password(user.password, db_user["password"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token({"sub": db_user["email"], "id": str(db_user["_id"])})
    return {"access_token": token, "token_type": "bearer"}

#LIST ALL USERS
@router.get(
    "/Users/",
    response_description="List all users",
    response_model=UserCollection,
    response_model_by_alias=False,
    dependencies=[Depends(require_admin)],
)
async def list_users():
    """
    List all of the user data in the database.

    The response is unpaginated and limited to 1000 results.
    """
    return UserCollection(users=await user_collection.find().to_list(1000))

#FIND A USER BY ID

@router.get(
    "/Users/{id}",
    response_description="Get a single user by id",
    response_model=UserModel,
    response_model_by_alias=False,
    dependencies=[Depends(require_admin)]
)
async def show_user(id: str):
    """
    Get the record for a specific user, looked up by `id`.
    """
    if (
        user := await user_collection.find_one({"_id": ObjectId(id)})
    ) is not None:
        return user

    raise HTTPException(status_code=404, detail=f"User {id} not found")

@router.put(
    "/Users/{id}",
    response_description="Update a user record",
    response_model=UserModel,
    response_model_by_alias=False,
)
async def update_user(
    id: str,
    user: UpdateUserModel = Body(...),
    auth = Depends(read_users_me),
):
    """
    Update individual fields of an existing user record.

    Only the owner of the account, or an admin, may update it.
    Only the provided fields will be updated.
    Any missing or `null` fields will be ignored.
    """
    # Only the account owner or an admin may update this user
    if auth["id"] != id:
        caller = await user_collection.find_one({"_id": ObjectId(auth["id"])})
        if not caller or not caller.get("is_admin", False):
            raise HTTPException(status_code=403, detail="Not allowed to update this user")

    user = {
        k: v for k, v in user.model_dump(by_alias=True).items() if v is not None
    }
    user.pop("is_admin", None)   # never let this route change the admin flag

    if "password" in user:
        user["password"] = hash_password(user["password"])

    if len(user) >= 1:
        update_result = await user_collection.find_one_and_update(
            {"_id": ObjectId(id)},
            {"$set": user},
            return_document=ReturnDocument.AFTER,
        )
        if update_result is not None:
            return update_result
        else:
            raise HTTPException(status_code=404, detail=f"User {id} not found")

    # The update is empty, but we should still return the matching document:
    if (existing_user := await user_collection.find_one({"_id": ObjectId(id)})) is not None:
        return existing_user

    raise HTTPException(status_code=404, detail=f"User {id} not found")


@router.delete("/users/{id}", response_description="Delete a user")
async def delete_user(id: str, user: UserLogin, auth = Depends(read_users_me)):
    """
    Remove a single user record from the database.
    """
    db_user = await user_collection.find_one({"_id": ObjectId(auth["id"])})
    if not db_user or not verify_password(user.password, db_user["password"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    delete_result = await user_collection.delete_one({"_id": db_user["_id"]})

    if delete_result.deleted_count == 1:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    raise HTTPException(status_code=404, detail=f"User {id} not found")