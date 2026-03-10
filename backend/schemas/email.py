from pydantic import BaseModel, EmailStr, Field


class ForgotCodeRequest(BaseModel):
    email: EmailStr = Field(..., description="注册邮箱")


class RegisterCodeRequest(BaseModel):
    email: EmailStr = Field(..., description="注册邮箱")

