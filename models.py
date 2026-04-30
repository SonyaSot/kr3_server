from pydantic import BaseModel
from typing import Optional

class UserCreate(BaseModel):
    username: str
    password: str


class UserInDB(BaseModel):
    username: str
    hashed_password: str
    role: str = "user" 


class Token(BaseModel):
    access_token: str
    token_type: str


class UserResponse(BaseModel):
    username: str
    role: str

class UserRegister(BaseModel):
    username: str
    password: str


class TodoCreate(BaseModel):
    title: str
    description: str = ""  

class TodoUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    completed: bool | None = None

class TodoResponse(BaseModel):
    id: int
    title: str
    description: str
    completed: bool
    
    class Config:
        from_attributes = True 