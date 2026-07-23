import os
from fastapi import FastAPI, HTTPException, Depends, Security, Query
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy import create_engine, Column, Integer, String, Text, or_
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# ==========================================
# 1. DATABASE SETUP
# ==========================================
DATABASE_URL = "sqlite:///./indian_law.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class LegalSectionDB(Base):
    __tablename__ = "sections"

    id = Column(Integer, primary_key=True, index=True)
    act_code = Column(String, index=True)
    act_name = Column(String)
    section_number = Column(String, index=True)
    title = Column(String)
    description = Column(Text)
    ipc_equivalent = Column(String, nullable=True)


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==========================================
# 2. SECURITY SETUP (API KEY)
# ==========================================
# Define your secret API Key (in real apps, store this in environment variables)
API_KEY = os.getenv("NYAYA_API_KEY")
API_KEY_NAME = "X-API-Key"

api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)


def verify_api_key(api_key: str = Security(api_key_header)):
    """Dependency that checks if the caller provided the correct API Key."""
    if not API_KEY:
        raise HTTPException(
            status_code=503,
            detail="API write access is not configured.",
        )

    if api_key == API_KEY:
        return api_key

    raise HTTPException(
        status_code=403,
        detail="Forbidden: Invalid or missing API Key in 'X-API-Key' header",
    )

# ==========================================
# 3. SCHEMAS
# ==========================================
class SectionCreate(BaseModel):
    act_code: str
    act_name: str
    section_number: str
    title: str
    description: str
    ipc_equivalent: Optional[str] = None


class SectionResponse(SectionCreate):
    id: int

    class Config:
        from_attributes = True


# ==========================================
# 4. FASTAPI APP & ENDPOINTS
# ==========================================
app = FastAPI(title="NyayaAPI - Secure Legal API", version="5.0.0")


@app.get("/")
def home():
    return {"message": "NyayaAPI is live with API Key protection on write routes!"}


# PUBLIC ENDPOINT: Anyone can fetch a section
@app.get("/api/v1/sections/{act}/{section_no}", response_model=SectionResponse)
def get_section(act: str, section_no: str, db: Session = Depends(get_db)):
    law = (
        db.query(LegalSectionDB)
        .filter(
            LegalSectionDB.act_code == act.lower(),
            LegalSectionDB.section_number == section_no,
        )
        .first()
    )

    if not law:
        raise HTTPException(status_code=404, detail="Section not found.")
    return law


# PUBLIC ENDPOINT: Anyone can search
@app.get("/api/v1/search", response_model=List[SectionResponse])
def search_law(
    q: str = Query(..., description="Search keyword"),
    act_code: Optional[str] = Query(None, description="Optional Act code filter"),
    db: Session = Depends(get_db),
):
    query = db.query(LegalSectionDB).filter(
        or_(
            LegalSectionDB.title.ilike(f"%{q}%"),
            LegalSectionDB.description.ilike(f"%{q}%"),
            LegalSectionDB.act_name.ilike(f"%{q}%"),
        )
    )

    if act_code:
        query = query.filter(LegalSectionDB.act_code == act_code.lower())

    return query.all()


# PROTECTED ENDPOINT: Requires valid API Key!
@app.post(
    "/api/v1/sections",
    response_model=SectionResponse,
    dependencies=[Depends(verify_api_key)],
)
def create_section(section: SectionCreate, db: Session = Depends(get_db)):
    existing = (
        db.query(LegalSectionDB)
        .filter(
            LegalSectionDB.act_code == section.act_code.lower(),
            LegalSectionDB.section_number == section.section_number,
        )
        .first()
    )

    if existing:
        raise HTTPException(status_code=400, detail="This section already exists.")

    db_section = LegalSectionDB(
        act_code=section.act_code.lower(),
        act_name=section.act_name,
        section_number=section.section_number,
        title=section.title,
        description=section.description,
        ipc_equivalent=section.ipc_equivalent,
    )
    db.add(db_section)
    db.commit()
    db.refresh(db_section)
    return db_section