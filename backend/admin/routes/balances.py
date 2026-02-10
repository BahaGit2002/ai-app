import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from db.database import get_db
from core.auth import get_current_user
from models.user import User, UserBalance, Transaction, Log
from services.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter()


class UpdateBalanceRequest(BaseModel):
    tokens: int | None = None
    has_unlimited: bool | None = False


@router.post("/users/{user_id}/balance")
def manage_user_balance(
    user_id: int,
    data: dict,
    current_admin: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Manage user balance (add tokens or set unlimited). Requires admin access."""
    user = db.query(User).get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if not user.balance:
        settings = get_settings(db)
        initial_tokens = settings.initial_tokens if settings else 100
        user.balance = UserBalance(
            user_id=user_id, tokens=initial_tokens, has_unlimited=False
        )
        db.add(user.balance)
        db.commit()
        db.refresh(user)

    tokens = data.get("tokens")
    has_unlimited = data.get("has_unlimited", False)

    if tokens is not None:
        user.balance.tokens = max(0, user.balance.tokens + tokens)
    user.balance.has_unlimited = has_unlimited

    db.commit()
    db.refresh(user.balance)

    logger.info(
        f"Admin {current_admin.id} updated balance for user {user_id}: "
        f"tokens={user.balance.tokens}, has_unlimited={has_unlimited}"
    )
    return {
        "message": "Balance updated",
        "user_id": user_id,
        "tokens": user.balance.tokens,
        "has_unlimited": user.balance.has_unlimited
    }


@router.post("/update-balance/{user_id}")
def update_balance(
    user_id: int,
    request: UpdateBalanceRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Update user balance or set unlimited status. Requires admin access."""
    user = db.query(User).get(user_id)
    if not user or not user.balance:
        raise HTTPException(
            status_code=404, detail="User or balance not found"
        )

    balance = user.balance

    if request.tokens is not None:
        if request.tokens < 0:
            raise HTTPException(
                status_code=400, detail="Tokens cannot be negative"
            )
        balance.tokens = max(0, balance.tokens + request.tokens)

    if request.has_unlimited is not None:
        balance.has_unlimited = request.has_unlimited

    log_details = f"Admin updated balance to {balance.tokens} tokens, unlimited={balance.has_unlimited}"
    log = Log(
        user_id=user_id,
        action="admin_balance_update",
        amount=request.tokens if request.tokens is not None else 0,
        source="admin_action",
        details=log_details
    )
    db.add(log)
    db.commit()
    db.refresh(balance)

    logger.info(
        f"Admin {current_admin.id} updated balance for user {user_id}: {log_details}"
    )
    return {
        "message": "Balance updated",
        "user_id": user_id,
        "tokens": balance.tokens,
        "has_unlimited": balance.has_unlimited
    }


@router.get("/balances")
def get_all_balances(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Retrieve balances of all users. Requires admin access."""
    balances = db.query(UserBalance).all()
    return [
        {
            "user_id": b.user_id,
            "tokens": b.tokens,
            "has_unlimited": b.has_unlimited
        }
        for b in balances
    ]


@router.get("/transactions")
def get_all_transactions(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Retrieve all transactions. Requires admin access."""
    transactions = db.query(Transaction).all()
    return [
        {
            "id": t.id,
            "user_id": t.user_id,
            "amount": t.amount,
            "transaction_type": t.transaction_type,
            "created_at": t.created_at.isoformat()
        }
        for t in transactions
    ]


@router.get("/users/{user_id}/transactions")
def get_user_transactions(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Retrieve transactions of a specific user. Requires admin access."""
    transactions = db.query(Transaction).filter(
        Transaction.user_id == user_id
    ).all()
    return [
        {
            "id": t.id,
            "user_id": t.user_id,
            "amount": t.amount,
            "transaction_type": t.transaction_type,
            "created_at": t.created_at.isoformat()
        }
        for t in transactions
    ]


@router.get("/logs")
def get_all_logs(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Retrieve all logs. Requires admin access."""
    logs = db.query(Log).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "amount": l.amount,
            "source": l.source,
            "details": l.details,
            "created_at": l.created_at.isoformat()
        }
        for l in logs
    ]


@router.get("/logs/{log_id}")
def get_log_details(
    log_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_user)
):
    """Retrieve details of a specific log. Requires admin access."""
    log = db.query(Log).get(log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Log not found")
    return {
        "id": log.id,
        "user_id": log.user_id,
        "action": log.action,
        "amount": log.amount,
        "source": log.source,
        "details": log.details,
        "created_at": log.created_at.isoformat()
    }
