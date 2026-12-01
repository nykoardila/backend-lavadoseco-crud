import os
from datetime import datetime
from typing import List, Optional
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("La variable de entorno DATABASE_URL no está configurada.")

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = create_engine(
    DATABASE_URL,
    connect_args={"sslmode": "require"} if "supabase.co" in DATABASE_URL else {},
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class OrdenLavado(Base):
    __tablename__ = "ordenes_lavado"

    id = Column(Integer, primary_key=True, index=True)
    cliente_nombre = Column(String(120), nullable=False)
    cliente_telefono = Column(String(30), nullable=False)
    tipo_prenda = Column(String(80), nullable=False)
    servicio = Column(String(80), nullable=False)
    estado = Column(String(40), default="Recibido")
    precio = Column(Float, nullable=False)
    creado_en = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="API Lavado en Seco - ADSO",
    description="API REST para gestión de órdenes de lavado en seco con FastAPI y PostgreSQL",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class OrdenCreate(BaseModel):
    cliente_nombre: str
    cliente_telefono: str
    tipo_prenda: str
    servicio: str
    precio: float


class OrdenUpdateEstado(BaseModel):
    estado: str


class OrdenResponse(BaseModel):
    id: int
    cliente_nombre: str
    cliente_telefono: str
    tipo_prenda: str
    servicio: str
    estado: str
    precio: float
    creado_en: datetime

    class Config:
        from_attributes = True


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def inicio():
    return {
        "mensaje": "API de Lavado en Seco activa",
        "documentacion": "/docs",
        "ordenes_endpoint": "/api/v1/ordenes",
    }


@app.post("/api/v1/ordenes", response_model=OrdenResponse, status_code=201)
def crear_orden(orden: OrdenCreate, db: Session = Depends(get_db)):
    nueva_orden = OrdenLavado(**orden.model_dump())
    db.add(nueva_orden)
    db.commit()
    db.refresh(nueva_orden)
    return nueva_orden


@app.get("/api/v1/ordenes", response_model=List[OrdenResponse])
def listar_ordenes(estado: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(OrdenLavado)
    if estado:
        query = query.filter(OrdenLavado.estado == estado)
    return query.order_by(OrdenLavado.id.desc()).all()


@app.get("/api/v1/ordenes/{orden_id}", response_model=OrdenResponse)
def obtener_orden(orden_id: int, db: Session = Depends(get_db)):
    orden = db.query(OrdenLavado).filter(OrdenLavado.id == orden_id).first()
    if not orden:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    return orden


@app.patch("/api/v1/ordenes/{orden_id}/estado", response_model=OrdenResponse)
def actualizar_estado(orden_id: int, payload: OrdenUpdateEstado, db: Session = Depends(get_db)):
    orden = db.query(OrdenLavado).filter(OrdenLavado.id == orden_id).first()
    if not orden:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    orden.estado = payload.estado
    db.commit()
    db.refresh(orden)
    return orden


@app.delete("/api/v1/ordenes/{orden_id}")
def eliminar_orden(orden_id: int, db: Session = Depends(get_db)):
    orden = db.query(OrdenLavado).filter(OrdenLavado.id == orden_id).first()
    if not orden:
        raise HTTPException(status_code=404, detail="Orden no encontrada")
    db.delete(orden)
    db.commit()
    return {"mensaje": f"Orden {orden_id} eliminada correctamente"}