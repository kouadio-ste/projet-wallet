from datetime import datetime
from fastapi.responses import Response
from repositories.transaction import get_transactions, transactions_to_csv
from fastapi import APIRouter, Depends, HTTPException, status
from models.account import AccountCreate, AccountType
from models.custom import CustomUser
from repositories.account import (
    create_account, 
    get_account_by_id, 
    get_my_accounts,
    remove_account
    )
from auth.user import get_current_user
from models.transaction import AmountIn
from repositories.transaction import apply_operation
from dependencies.helpers import OVERDRAFT_LIMIT

router = APIRouter(
    tags=["Account Management"],
    prefix="/accounts"
)

@router.post("/create")
def create_account_endpoint(account: AccountCreate, current_user: CustomUser = Depends(get_current_user)):
    """
    Choose 'savings' or 'checking' as account_type when creating an account."""
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only create accounts for yourself.")
    
    new_account = create_account(account)
    return {"message": "Account created successfully", "data": new_account}

@router.get("/all")
def get_my_accounts_endpoints(current_user: CustomUser = Depends(get_current_user)):
    accounts = get_my_accounts(current_user.user_id)
    return {"message": "Account list", "data": accounts}


@router.get("/{account_id}")
def get_account_by_id_endpoint(account_id: int, current_user: CustomUser = Depends(get_current_user)):
    account = get_account_by_id(account_id)
    
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own accounts.")
    
    return {"message": "Account retrieved successfully", "data": account}


@router.delete("/{account_id}")
def remove_user_account(account_id: int, current_user: CustomUser = Depends(get_current_user)):
    account = get_account_by_id(account_id)

    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
        
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own accounts.")

    remove_account(current_user.user_id, account_id)

    return {"message": "Account delete successfully", "data": None}
def get_owned_account(account_id: int, current_user: CustomUser):
    """Retourne le compte s'il existe et appartient à l'utilisateur, sinon erreur 404/403."""
    account = get_account_by_id(account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    if account.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own accounts.")
    return account


@router.post("/{account_id}/deposit")
def deposit_endpoint(account_id: int, body: AmountIn, current_user: CustomUser = Depends(get_current_user)):
    get_owned_account(account_id, current_user)
    new_balance = apply_operation(account_id, "deposit", body.amount)
    return {"message": "Deposit successful", "data": {"balance": new_balance}}


@router.post("/{account_id}/withdraw")
def withdraw_endpoint(account_id: int, body: AmountIn, current_user: CustomUser = Depends(get_current_user)):
    account = get_owned_account(account_id, current_user)

    limit = OVERDRAFT_LIMIT if account.account_type == AccountType.CHECKING else 0
    if account.balance - body.amount < -limit:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient funds")

    new_balance = apply_operation(account_id, "withdraw", body.amount)
    return {"message": "Withdrawal successful", "data": {"balance": new_balance}}
def check_period(debut: str | None, fin: str | None):
    """Vérifie le format des dates (AAAA-MM-JJ) et que debut <= fin."""
    for name, value in (("debut", debut), ("fin", fin)):
        if value:
            try:
                datetime.strptime(value, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                                    detail=f"'{name}' doit etre au format AAAA-MM-JJ")
    if debut and fin and debut > fin:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="'debut' doit etre avant 'fin'")


@router.get("/{account_id}/transactions")
def list_transactions(account_id: int, debut: str | None = None, fin: str | None = None,
                      current_user: CustomUser = Depends(get_current_user)):
    get_owned_account(account_id, current_user)
    check_period(debut, fin)
    rows = get_transactions(account_id, debut, fin)
    return {"message": "Transactions list", "data": rows}


@router.get("/{account_id}/transactions/export")
def export_transactions(account_id: int, debut: str | None = None, fin: str | None = None,
                        current_user: CustomUser = Depends(get_current_user)):
    get_owned_account(account_id, current_user)
    check_period(debut, fin)
    csv_text = transactions_to_csv(get_transactions(account_id, debut, fin))
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="transactions_{account_id}.csv"'},
    )
    

