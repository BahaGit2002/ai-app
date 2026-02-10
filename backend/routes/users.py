from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db.database import pwd_context
from core.enums import Roles
from models.user import User, UserBalance, Transaction, TransactionType, Log
from db.database import get_db
from routes.auth import get_settings
from core.auth import get_current_user
from core.dependencies import check_access_dependency
from schemas import UserProfileResponse, AddTransactionRequest, ChangePasswordRequest, \
    UpdateProfileRequest, SpendTokensRequest

router = APIRouter(prefix="/api/users", tags=["users"], dependencies=[Depends(check_access_dependency)])
router.ALLOWED_ROLE = Roles.USER


@router.get("/me", response_model=UserProfileResponse, summary="Get current user profile")
def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/change-password", summary="Change user password")
def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """ Change user password """
    try:
        if not all([request.currentPassword, request.newPassword, request.confirmNewPassword]):
            raise HTTPException(status_code=400, detail="Все поля обязательны")

        if request.newPassword != request.confirmNewPassword:
            raise HTTPException(status_code=400, detail="Новые пароли не совпадают")

        if not pwd_context.verify(request.currentPassword, current_user.password):
            raise HTTPException(status_code=401, detail="Текущий пароль неверен")

        if pwd_context.verify(request.newPassword, current_user.password):
            raise HTTPException(status_code=400, detail="Новый пароль должен отличаться от текущего")

        current_user.password = pwd_context.hash(request.newPassword)

        try:
            db.commit()
            return {"message": "Пароль успешно обновлён"}
        except Exception as e:
            db.rollback()
            raise HTTPException(status_code=500, detail=f"Ошибка при обновлении пароля: {str(e)}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/update-profile", summary="Update user profile")
def update_profile(
    request: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user profile."""
    if not request.email or not request.first_name:
        raise HTTPException(status_code=400, detail="Email и имя обязательны")

    if request.email != current_user.email:
        existing_user = db.query(User).filter(
            User.email == request.email,
            User.id != current_user.id
        ).first()
        if existing_user:
            raise HTTPException(status_code=400, detail="Email уже занят другим пользователем")

    current_user.email = request.email
    current_user.first_name = request.first_name
    current_user.last_name = request.last_name
    current_user.middle_name = request.middle_name
    current_user.about = request.about
    current_user.phone = request.phone
    current_user.location = request.location

    try:
        db.commit()
        db.refresh(current_user)
        return {"message": "Профиль успешно обновлён"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка при обновлении профиля: {str(e)}")


@router.get("/balance", summary="Get user balance")
def get_balance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get the current user's balance."""
    if not current_user.balance:
        settings = get_settings(db)
        initial_tokens = settings.initial_tokens if settings else 100

        current_user.balance = UserBalance(
            user_id=current_user.id,
            tokens=initial_tokens,
            has_unlimited=False
        )
        db.add(current_user.balance)
        db.commit()
        db.refresh(current_user)

    return {
        "user_id": current_user.id,
        "tokens": current_user.balance.tokens,
        "has_unlimited": current_user.balance.has_unlimited
    }


@router.post("/spend-tokens", summary="Spend tokens and log the transaction")
def spend_tokens(
    request: SpendTokensRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Spend tokens and log the transaction."""
    if request.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")

    balance = current_user.balance
    if not balance:
        raise HTTPException(status_code=404, detail="Balance not found")

    if balance.has_unlimited or balance.tokens >= request.amount:
        if not balance.has_unlimited:
            balance.tokens -= request.amount
            transaction = Transaction(
                user_id=current_user.id,
                amount=request.amount,
                transaction_type=TransactionType.DEBIT
            )
            db.add(transaction)
            db.commit()
            db.refresh(balance)
        return {"message": f"Spent {request.amount} tokens", "remaining": balance.tokens}

    raise HTTPException(status_code=400, detail="Insufficient tokens")


@router.post("/add-transaction", summary="Manually add a transaction (e.g., credit tokens)")
def add_transaction(
    request: AddTransactionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Manually add a transaction (e.g., credit tokens). Requires user auth."""
    if request.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")

    valid_types = ["credit", "debit"]
    if request.transaction_type not in valid_types:
        raise HTTPException(status_code=400, detail="Invalid transaction type. Use 'credit' or 'debit'")

    balance = current_user.balance
    if not balance:
        raise HTTPException(status_code=404, detail="Balance not found")

    if request.transaction_type == "credit":
        balance.tokens += request.amount
        transaction_type = TransactionType.CREDIT
    else:  # debit
        if balance.tokens < request.amount:
            raise HTTPException(status_code=400, detail="Insufficient tokens for debit")
        balance.tokens -= request.amount
        transaction_type = TransactionType.DEBIT

    transaction = Transaction(
        user_id=current_user.id,
        amount=request.amount,
        transaction_type=transaction_type
    )
    db.add(transaction)

    log = Log(
        user_id=current_user.id,
        action=request.transaction_type,
        amount=request.amount,
        source="user_action",
        details=f"Manual {request.transaction_type} by user {current_user.id}"
    )
    db.add(log)

    db.commit()
    db.refresh(balance)

    return {
        "message": "Transaction recorded",
        "remaining": balance.tokens,
        "transaction_type": request.transaction_type
    }
