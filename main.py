from fastapi import FastAPI, Depends, HTTPException, status, Request
from datetime import timedelta
from fastapi.responses import JSONResponse
from models import UserCreate, UserInDB, Token, UserResponse, UserRegister, TodoCreate, TodoUpdate, TodoResponse
from auth import verify_password, get_password_hash, create_access_token, get_current_user, check_role
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from database import get_db_connection  
import secrets
import os
from dotenv import load_dotenv

load_dotenv()

limiter = Limiter(key_func=get_remote_address)
app = FastAPI()
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

fake_users_db = {}

MODE = os.getenv("MODE", "DEV")
DOCS_USER = os.getenv("DOCS_USER", "admin")
DOCS_PASSWORD = os.getenv("DOCS_PASSWORD", "secret")


if MODE == "PROD":
    app.docs_url = None
    app.redoc_url = None
    app.openapi_url = None
elif MODE == "DEV":
    from fastapi.security import HTTPBasic, HTTPBasicCredentials
    security = HTTPBasic()

    def check_docs_auth(credentials: HTTPBasicCredentials = Depends(security)):
        correct_username = secrets.compare_digest(credentials.username, DOCS_USER)
        correct_password = secrets.compare_digest(credentials.password, DOCS_PASSWORD)
        if not (correct_username and correct_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Basic"},
            )
        return True
    
    pass 


@app.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit("1/minute") 
async def register(request: Request, user_data: UserCreate):
    if user_data.username in fake_users_db:
        raise HTTPException(status_code=409, detail="User already exists")
    
    hashed_pw = get_password_hash(user_data.password)

    role = "admin" if len(fake_users_db) == 0 else "user"
    
    new_user = UserInDB(
        username=user_data.username,
        hashed_password=hashed_pw,
        role=role
    )
    fake_users_db[user_data.username] = new_user
    return {"message": "New user created", "role": role}


@app.post("/login", response_model=Token)
@limiter.limit("5/minute") # 5 попыток в минуту
async def login(request: Request, user_data: UserCreate):
    user = fake_users_db.get(user_data.username)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Authorization failed")
    
    access_token_expires = timedelta(minutes=30)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/protected_resource")
async def protected_route(current_user: str = Depends(get_current_user)):
    return {"message": f"Access granted for {current_user}"}


@app.get("/admin_panel")
async def admin_route(user: UserInDB = Depends(check_role("admin"))):
    return {"message": "Welcome Admin! Here is secret data.", "users_count": len(fake_users_db)}


@app.get("/public_info")
async def public_info():
    return {"info": "This is public info available for everyone"}


@app.post("/register_sqlite", status_code=status.HTTP_201_CREATED)
async def register_sqlite(user_data: UserRegister):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT id FROM users WHERE username = ?", 
        (user_data.username,)
    )
    existing_user = cursor.fetchone()
    
    if existing_user:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists"
        )
    
    cursor.execute(
        "INSERT INTO users (username, password) VALUES (?, ?)",
        (user_data.username, user_data.password)
    )
    
    conn.commit()
    conn.close()
    
    return {"message": "User registered successfully!"}


@app.post("/todos", response_model=TodoResponse, status_code=status.HTTP_201_CREATED)
async def create_todo(todo: TodoCreate):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        "INSERT INTO todos (title, description, completed) VALUES (?, ?, ?)",
        (todo.title, todo.description, False)
    )
    
    conn.commit()
    todo_id = cursor.lastrowid
    conn.close()
    
    return {"id": todo_id, "title": todo.title, "description": todo.description, "completed": False}

@app.get("/todos/{todo_id}", response_model=TodoResponse)
async def get_todo(todo_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    todo = cursor.fetchone()
    conn.close()
    
    if not todo:
        raise HTTPException(status_code=404, detail="Todo not found")
    
    return dict(todo)

@app.put("/todos/{todo_id}", response_model=TodoResponse)
async def update_todo(todo_id: int, todo_update: TodoUpdate):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
    existing_todo = cursor.fetchone()
    
    if not existing_todo:
        conn.close()
        raise HTTPException(status_code=404, detail="Todo not found")
    
    title = todo_update.title if todo_update.title is not None else existing_todo['title']
    description = todo_update.description if todo_update.description is not None else existing_todo['description']
    completed = todo_update.completed if todo_update.completed is not None else existing_todo['completed']
    
    cursor.execute(
        "UPDATE todos SET title = ?, description = ?, completed = ? WHERE id = ?",
        (title, description, completed, todo_id)
    )
    
    conn.commit()
    conn.close()
    
    return {"id": todo_id, "title": title, "description": description, "completed": completed}

@app.delete("/todos/{todo_id}")
async def delete_todo(todo_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    conn.commit()
    
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Todo not found")
    
    conn.close()
    return {"message": "Todo deleted successfully"}
