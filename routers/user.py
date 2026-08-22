from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import get_current_user
from models import User
from schemas import UserResponse, UserUpdate

router = APIRouter()


@router.get("/profile", response_model=UserResponse)
async def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/profile", response_model=UserResponse)
async def update_profile(
    body: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if body.name is not None:
        current_user.name = body.name
    if body.emergency_contact_name is not None:
        current_user.emergency_contact_name = body.emergency_contact_name
    if body.emergency_contact_phone is not None:
        current_user.emergency_contact_phone = body.emergency_contact_phone
    if body.emergency_contact_email is not None:
        current_user.emergency_contact_email = body.emergency_contact_email
    if body.location_city is not None:
        current_user.location_city = body.location_city

    await db.commit()
    await db.refresh(current_user)
    return current_user
