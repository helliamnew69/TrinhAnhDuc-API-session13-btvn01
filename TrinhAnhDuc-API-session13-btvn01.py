from datetime import datetime, timezone
from typing import Optional, List, Any
 
from fastapi import FastAPI, Depends, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, field_validator, ConfigDict
 
from sqlalchemy import Column, Integer, String, Float, create_engine
from sqlalchemy.orm import sessionmaker, Session, declarative_base
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
 
 

DATABASE_URL = "mysql+pymysql://root:password@localhost:3306/canteen_db"
 
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
 
 
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
 
 

class MenuItem(Base):
    __tablename__ = "menu_items"
 
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    dish_code = Column(String(50), unique=True, nullable=False, index=True)
    dish_name = Column(String(100), nullable=False)
    calorie_count = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    status = Column(String(30), default="AVAILABLE", nullable=False)
 
 

 
 
ALLOWED_STATUS = {"AVAILABLE", "OUT_OF_STOCK"}
 
 

class MenuItemCreate(BaseModel):
    dish_code: str
    dish_name: str
    calorie_count: int
    price: float
    status: Optional[str] = "AVAILABLE"
 
    @field_validator("dish_code")
    @classmethod
    def dish_code_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("dish_code không được để rỗng")
        return v.strip()
 
    @field_validator("dish_name")
    @classmethod
    def dish_name_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("dish_name không được để rỗng")
        return v.strip()
 
    @field_validator("calorie_count")
    @classmethod
    def calorie_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("calorie_count phải là số lớn hơn 0")
        return v
 
    @field_validator("price")
    @classmethod
    def price_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("price phải là số lớn hơn 0")
        return v
 
    @field_validator("status")
    @classmethod
    def status_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ALLOWED_STATUS:
            raise ValueError(f"status chỉ được nhận giá trị trong {ALLOWED_STATUS}")
        return v
 
 
class MenuItemUpdate(BaseModel):
    """Dùng cho PUT - tất cả các trường đều optional để hỗ trợ cập nhật một phần."""
    dish_code: Optional[str] = None
    dish_name: Optional[str] = None
    calorie_count: Optional[int] = None
    price: Optional[float] = None
    status: Optional[str] = None
 
    @field_validator("dish_code")
    @classmethod
    def dish_code_not_empty(cls, v):
        if v is not None and not v.strip():
            raise ValueError("dish_code không được để rỗng")
        return v.strip() if v is not None else v
 
    @field_validator("dish_name")
    @classmethod
    def dish_name_not_empty(cls, v):
        if v is not None and not v.strip():
            raise ValueError("dish_name không được để rỗng")
        return v.strip() if v is not None else v
 
    @field_validator("calorie_count")
    @classmethod
    def calorie_positive(cls, v):
        if v is not None and v <= 0:
            raise ValueError("calorie_count phải là số lớn hơn 0")
        return v
 
    @field_validator("price")
    @classmethod
    def price_positive(cls, v):
        if v is not None and v <= 0:
            raise ValueError("price phải là số lớn hơn 0")
        return v
 
    @field_validator("status")
    @classmethod
    def status_valid(cls, v):
        if v is not None and v not in ALLOWED_STATUS:
            raise ValueError(f"status chỉ được nhận giá trị trong {ALLOWED_STATUS}")
        return v
 
 
class MenuItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
 
    id: int
    dish_code: str
    dish_name: str
    calorie_count: int
    price: float
    status: str
 
 

class AppException(Exception):
    """Ngoại lệ nghiệp vụ dùng để trả về response chuẩn hóa (vd: 404, 409...)."""
 
    def __init__(self, status_code: int, message: str, error: str):
        self.status_code = status_code
        self.message = message
        self.error = error
 
 
def build_response(
    status_code: int,
    message: str,
    error: Optional[str],
    data: Any,
    path: str,
) -> dict:
    return {
        "statusCode": status_code,
        "message": message,
        "error": error,
        "data": data,
        "path": path,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
 
 
app = FastAPI(title="Menu Items CRUD API")
 
 
@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    return JSONResponse(
        status_code=exc.status_code,
        content=build_response(
            status_code=exc.status_code,
            message=exc.message,
            error=exc.error,
            data=None,
            path=str(request.url.path),
        ),
    )
 
 
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Không để lộ stack trace, chỉ trả về thông điệp lỗi rút gọn
    first_error = exc.errors()[0] if exc.errors() else {}
    msg = first_error.get("msg", "Dữ liệu đầu vào không hợp lệ")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=build_response(
            status_code=422,
            message=msg,
            error="Unprocessable Entity",
            data=None,
            path=str(request.url.path),
        ),
    )
 
 
@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    # Bắt mọi lỗi hệ thống không lường trước, tuyệt đối không lộ Stack Trace ra ngoài
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=build_response(
            status_code=500,
            message="Đã có lỗi xảy ra trong hệ thống",
            error="Internal Server Error",
            data=None,
            path=str(request.url.path),
        ),
    )
 
 

 
@app.post("/menu-items", status_code=status.HTTP_201_CREATED)
def create_menu_item(payload: MenuItemCreate, request: Request, db: Session = Depends(get_db)):
    try:
        existing = db.query(MenuItem).filter(MenuItem.dish_code == payload.dish_code).first()
        if existing:
            raise AppException(
                status_code=status.HTTP_409_CONFLICT,
                message="dish_code đã tồn tại trong hệ thống",
                error="Conflict",
            )
 
        new_item = MenuItem(
            dish_code=payload.dish_code,
            dish_name=payload.dish_name,
            calorie_count=payload.calorie_count,
            price=payload.price,
            status=payload.status or "AVAILABLE",
        )
        db.add(new_item)
        db.commit()
        db.refresh(new_item)
 
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content=build_response(
                status_code=201,
                message="Thêm món ăn thành công",
                error=None,
                data=MenuItemResponse.model_validate(new_item).model_dump(),
                path=str(request.url.path),
            ),
        )
    except AppException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            message="dish_code đã tồn tại trong hệ thống",
            error="Conflict",
        )
    except SQLAlchemyError:
        db.rollback()
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Đã có lỗi xảy ra khi thêm món ăn",
            error="Internal Server Error",
        )
 
 
@app.get("/menu-items")
def get_all_menu_items(request: Request, db: Session = Depends(get_db)):
    items: List[MenuItem] = db.query(MenuItem).all()
    data = [MenuItemResponse.model_validate(item).model_dump() for item in items]
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=build_response(
            status_code=200,
            message="Lấy danh sách món ăn thành công",
            error=None,
            data=data,
            path=str(request.url.path),
        ),
    )
 
 
@app.get("/menu-items/{item_id}")
def get_menu_item(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not item:
        raise AppException(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Menu item not found",
            error="Not Found",
        )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=build_response(
            status_code=200,
            message="Lấy thông tin món ăn thành công",
            error=None,
            data=MenuItemResponse.model_validate(item).model_dump(),
            path=str(request.url.path),
        ),
    )
 
 
@app.put("/menu-items/{item_id}")
def update_menu_item(
    item_id: int,
    payload: MenuItemUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    try:
        item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
        if not item:
            raise AppException(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Menu item not found",
                error="Not Found",
            )
 
        update_data = payload.model_dump(exclude_unset=True)
 
        # Nếu có cập nhật dish_code, kiểm tra trùng lặp với bản ghi khác
        if "dish_code" in update_data:
            duplicate = (
                db.query(MenuItem)
                .filter(MenuItem.dish_code == update_data["dish_code"], MenuItem.id != item_id)
                .first()
            )
            if duplicate:
                raise AppException(
                    status_code=status.HTTP_409_CONFLICT,
                    message="dish_code đã tồn tại trong hệ thống",
                    error="Conflict",
                )
 
        # Ghi đè thuộc tính trực tiếp vào đối tượng SQLAlchemy Model, giữ nguyên id gốc
        for field, value in update_data.items():
            if field == "id":
                continue
            setattr(item, field, value)
 
        db.commit()
        db.refresh(item)
 
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=build_response(
                status_code=200,
                message="Cập nhật món ăn thành công",
                error=None,
                data=MenuItemResponse.model_validate(item).model_dump(),
                path=str(request.url.path),
            ),
        )
    except AppException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise AppException(
            status_code=status.HTTP_409_CONFLICT,
            message="dish_code đã tồn tại trong hệ thống",
            error="Conflict",
        )
    except SQLAlchemyError:
        db.rollback()
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Đã có lỗi xảy ra khi cập nhật món ăn",
            error="Internal Server Error",
        )
 
 
@app.delete("/menu-items/{item_id}")
def delete_menu_item(item_id: int, request: Request, db: Session = Depends(get_db)):
    try:
        item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
        if not item:
            raise AppException(
                status_code=status.HTTP_404_NOT_FOUND,
                message="Menu item not found",
                error="Not Found",
            )
 
        db.delete(item)
        db.commit()
 
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=build_response(
                status_code=200,
                message="Xóa món ăn thành công",
                error=None,
                data=None,
                path=str(request.url.path),
            ),
        )
    except AppException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise AppException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Đã có lỗi xảy ra khi xóa món ăn",
            error="Internal Server Error",
        )
 
 


if __name__ == "__main__":
    import uvicorn
 
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)