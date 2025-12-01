from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import create_engine, Column, Integer, String, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel
import os
from typing import List
import time
from contextlib import asynccontextmanager

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@db:5432/mydb")

# SQLAlchemy setup
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Database model
class Item(Base):
    __tablename__ = "items"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(String, nullable=True)

# Pydantic model
class ItemBase(BaseModel):
    name: str
    description: str = None

class ItemCreate(ItemBase):
    pass

class ItemModel(ItemBase):
    id: int

    class Config:
        from_attributes = True

def wait_for_db():
    """Wait for the database to be available"""
    max_retries = 5
    retry_delay = 2  # seconds
    
    for attempt in range(max_retries):
        try:
            with engine.connect() as conn:
                # Try to execute a simple query
                conn.execute(text("SELECT 1"))
                print("✅ Database connection successful!")
                return True
        except Exception as e:
            if attempt == max_retries - 1:
                print(f"❌ Failed to connect to database after {max_retries} attempts")
                raise
            print(f"⚠️ Waiting for database... (attempt {attempt + 1}/{max_retries})")
            time.sleep(retry_delay)
    return False

def create_tables():
    """Create database tables if they don't exist"""
    try:
        Base.metadata.create_all(bind=engine)
        print("✅ Database tables created")
    except Exception as e:
        print(f"❌ Error creating database tables: {e}")
        raise

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# FastAPI app with lifespan event
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Code to run on startup
    print("🚀 Starting up...")
    if wait_for_db():
        create_tables()
    yield
    # Code to run on shutdown
    print("👋 Shutting down...")

app = FastAPI(lifespan=lifespan)

# Root endpoint
@app.get("/")
def read_root():
    return {
        "message": "Welcome to the FastAPI + PostgreSQL + Docker Example",
        "endpoints": [
            "GET / - This page",
            "POST /items/ - Create a new item",
            "GET /items/ - List all items",
            "GET /items/{item_id} - Get item by ID"
        ]
    }

# API Endpoints
@app.post("/items/", response_model=ItemModel, status_code=201)
def create_item(item: ItemCreate, db: Session = Depends(get_db)):
    """Create a new item"""
    db_item = Item(**item.dict())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

@app.get("/items/", response_model=List[ItemModel])
def read_items(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get all items with pagination"""
    items = db.query(Item).offset(skip).limit(limit).all()
    return items

@app.get("/items/{item_id}", response_model=ItemModel)
def read_item(item_id: int, db: Session = Depends(get_db)):
    """Get item by ID"""
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return db_item
