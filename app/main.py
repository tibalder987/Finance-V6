from datetime import datetime
from fastapi import FastAPI, Request, Depends, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from pydantic import BaseModel
import io
import csv

from app.database import get_db
from app.seed import init_db
from app.models import Position, Transaction, CashFlow, Setting
from app.services import compute_dashboard, refresh_prices, parse_bourse_direct_excel, create_snapshot, export_positions_excel

app = FastAPI(title="Patrimoine Cockpit V6")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

init_db()

class PositionPayload(BaseModel):
    pocket: str = "Poche investie"
    asset_class: str = "Non classé"
    subclass: str = ""
    product: str
    isin: str = ""
    ticker: str = ""
    yahoo_symbol: str = ""
    currency: str = "EUR"
    platform: str = "Bourse Direct"
    provider: str = ""
    status: str = "Actif"
    target_amount: float = 0
    target_price: float = 0
    target_quantity: float = 0
    quantity: float = 0
    avg_cost: float = 0
    current_price: float = 0
    prudent_yield: float = 0
    central_yield: float = 0
    high_yield: float = 0
    distribution_frequency: str = "Aucune"
    expected_cashflow: float = 0
    thesis: str = ""
    main_risk: str = ""
    credit_risk: float = 0
    liquidity_risk: float = 0
    fx_risk: float = 0
    complexity_risk: float = 0
    drawdown_risk: float = 0
    risk_score: float = 0
    horizon: str = "6-12 mois"
    conviction: str = "Moyenne"
    pilot_status: str = "Conserver"
    reinforce_trigger: str = ""
    reduce_trigger: str = ""
    comment: str = ""
    phase_now: float = 0
    phase_m1: float = 0
    phase_m2: float = 0
    execution_status: str = "À exécuter"

class SnapshotPayload(BaseModel):
    month: str
    comment: str = ""

class SettingPayload(BaseModel):
    key: str
    value: str

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/health")
def health():
    return {"ok": True, "app": "patrimoine-cockpit-v6"}

@app.get("/api/bootstrap")
def bootstrap(db: Session = Depends(get_db)):
    return compute_dashboard(db)

@app.post("/api/positions")
def create_position(payload: PositionPayload, db: Session = Depends(get_db)):
    p = Position(**payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"ok": True, "id": p.id}

@app.put("/api/positions/{position_id}")
def update_position(position_id: int, payload: PositionPayload, db: Session = Depends(get_db)):
    p = db.query(Position).filter(Position.id == position_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Position introuvable")
    data = payload.model_dump()
    for k, v in data.items():
        setattr(p, k, v)
    db.commit()
    return {"ok": True}

@app.delete("/api/positions/{position_id}")
def delete_position(position_id: int, db: Session = Depends(get_db)):
    p = db.query(Position).filter(Position.id == position_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Position introuvable")
    db.delete(p)
    db.commit()
    return {"ok": True}

@app.post("/api/prices/refresh")
def refresh_all_prices(db: Session = Depends(get_db)):
    return refresh_prices(db)

@app.post("/api/import/bourse-direct")
async def import_bourse_direct(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    rows = parse_bourse_direct_excel(content)
    created = 0
    for row in rows:
        p = Position(**row)
        db.add(p)
        created += 1
    db.commit()
    return {"ok": True, "created": created, "message": f"{created} lignes importées. Complète les Yahoo Symbols manquants avant refresh prix."}

@app.post("/api/snapshots")
def snapshot(payload: SnapshotPayload, db: Session = Depends(get_db)):
    snap = create_snapshot(db, payload.month, payload.comment)
    return {"ok": True, "id": snap.id}

@app.get("/api/export/excel")
def export_excel(db: Session = Depends(get_db)):
    content = export_positions_excel(db)
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=patrimoine_cockpit_export.xlsx"}
    )

@app.get("/api/export/csv")
def export_csv(db: Session = Depends(get_db)):
    payload = compute_dashboard(db)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(payload["positions"][0].keys()) if payload["positions"] else ["empty"])
    writer.writeheader()
    for row in payload["positions"]:
        writer.writerow(row)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=positions.csv"}
    )

@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    return {s.key: s.value for s in db.query(Setting).all()}

@app.post("/api/settings")
def set_setting(payload: SettingPayload, db: Session = Depends(get_db)):
    s = db.query(Setting).filter(Setting.key == payload.key).first()
    if not s:
        s = Setting(key=payload.key, value=payload.value)
        db.add(s)
    else:
        s.value = payload.value
    db.commit()
    return {"ok": True}
