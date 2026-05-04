from datetime import datetime
from io import BytesIO
from zipfile import ZipFile
import re
import xml.etree.ElementTree as ET
from typing import Dict, Any, List
import pandas as pd
import yfinance as yf
from sqlalchemy.orm import Session
from app.models import Position, Snapshot, Setting

def safe_float(v, default=0.0):
    try:
        if v is None or v == "":
            return default
        if isinstance(v, str):
            v = v.replace("€", "").replace("%", "").replace(" ", "").replace(",", ".")
        x = float(v)
        return x if x == x else default
    except Exception:
        return default

def pos_value(p: Position) -> float:
    return safe_float(p.quantity) * safe_float(p.current_price)

def target_value(p: Position) -> float:
    return safe_float(p.target_amount)

def pl_value(p: Position) -> float:
    return safe_float(p.quantity) * (safe_float(p.current_price) - safe_float(p.avg_cost))

def as_dict(p: Position, total_current: float, total_target: float) -> Dict[str, Any]:
    current_value = pos_value(p)
    target = target_value(p)
    gap = current_value - target
    auto = auto_decision(p, total_current)
    return {
        "id": p.id,
        "pocket": p.pocket,
        "asset_class": p.asset_class,
        "subclass": p.subclass,
        "product": p.product,
        "isin": p.isin,
        "ticker": p.ticker,
        "yahoo_symbol": p.yahoo_symbol,
        "currency": p.currency,
        "platform": p.platform,
        "provider": p.provider,
        "status": p.status,
        "target_amount": target,
        "target_weight": target / total_target * 100 if total_target else 0,
        "target_price": p.target_price,
        "target_quantity": p.target_quantity,
        "quantity": p.quantity,
        "avg_cost": p.avg_cost,
        "current_price": p.current_price,
        "current_value": current_value,
        "current_weight": current_value / total_current * 100 if total_current else 0,
        "gap_value": gap,
        "gap_pct": gap / target * 100 if target else 0,
        "pl": pl_value(p),
        "pl_pct": ((safe_float(p.current_price) / safe_float(p.avg_cost)) - 1) * 100 if safe_float(p.avg_cost) else 0,
        "last_price_update": p.last_price_update,
        "prudent_yield": p.prudent_yield,
        "central_yield": p.central_yield,
        "high_yield": p.high_yield,
        "distribution_frequency": p.distribution_frequency,
        "expected_cashflow": p.expected_cashflow,
        "thesis": p.thesis,
        "main_risk": p.main_risk,
        "credit_risk": p.credit_risk,
        "liquidity_risk": p.liquidity_risk,
        "fx_risk": p.fx_risk,
        "complexity_risk": p.complexity_risk,
        "drawdown_risk": p.drawdown_risk,
        "risk_score": p.risk_score,
        "horizon": p.horizon,
        "conviction": p.conviction,
        "pilot_status": p.pilot_status,
        "auto_decision": auto,
        "reinforce_trigger": p.reinforce_trigger,
        "reduce_trigger": p.reduce_trigger,
        "review_date": p.review_date,
        "comment": p.comment,
        "phase_now": p.phase_now,
        "phase_m1": p.phase_m1,
        "phase_m2": p.phase_m2,
        "execution_status": p.execution_status,
        "needs_yahoo_symbol": not bool(p.yahoo_symbol) and p.ticker != "CASH",
    }

def auto_decision(p: Position, total_current: float) -> str:
    current = pos_value(p)
    target = target_value(p)
    if p.status and p.status.lower() == "clôturé":
        return "Vendre"
    if not target:
        return p.pilot_status or "Conserver"
    gap_pct = (current - target) / target * 100
    risk = safe_float(p.risk_score)
    if gap_pct < -15 and risk <= 5:
        return "Renforcer"
    if gap_pct > 20:
        return "Alléger"
    if risk >= 7 and p.conviction.lower() == "faible":
        return "Réduire"
    if p.yahoo_symbol == "" and p.ticker not in ("CASH", ""):
        return "À compléter"
    return "Conserver"

def compute_dashboard(db: Session) -> Dict[str, Any]:
    positions = db.query(Position).order_by(Position.id.asc()).all()
    total_current = sum(pos_value(p) for p in positions)
    total_target = sum(target_value(p) for p in positions)
    positions_payload = [as_dict(p, total_current, total_target) for p in positions]

    def group_sum(field):
        out = {}
        for p in positions_payload:
            key = p.get(field) or "Non défini"
            out[key] = out.get(key, 0) + p["current_value"]
        return [{"label": k, "value": v} for k, v in sorted(out.items(), key=lambda x: -x[1])]

    def group_target(field):
        out = {}
        for p in positions_payload:
            key = p.get(field) or "Non défini"
            out[key] = out.get(key, 0) + p["target_amount"]
        return [{"label": k, "value": v} for k, v in sorted(out.items(), key=lambda x: -x[1])]

    invested = sum(p["current_value"] for p in positions_payload if p["pocket"] == "Poche investie 250k")
    security = sum(p["current_value"] for p in positions_payload if p["pocket"] == "Sécurité locale")
    reserve = sum(p["current_value"] for p in positions_payload if p["pocket"] == "Réserve externalisée")
    gold = sum(p["current_value"] for p in positions_payload if p["asset_class"] == "Couverture")
    pl = sum(p["pl"] for p in positions_payload)
    cashflow = sum(safe_float(p["expected_cashflow"]) for p in positions_payload)
    central_income = sum(safe_float(p["target_amount"]) * safe_float(p["central_yield"]) / 100 for p in positions_payload)
    risk_score = weighted_avg([(p["risk_score"], p["target_amount"]) for p in positions_payload])
    deployable = sum(p["target_amount"] for p in positions_payload if p["pocket"] != "Sécurité locale")
    deployed = sum(p["current_value"] for p in positions_payload if p["pocket"] != "Sécurité locale")
    top3 = sorted(positions_payload, key=lambda x: x["current_value"], reverse=True)[:3]
    top3_weight = sum(p["current_value"] for p in top3) / total_current * 100 if total_current else 0

    snapshots = db.query(Snapshot).order_by(Snapshot.month.asc()).all()
    snap_payload = [{
        "month": s.month,
        "total_value": s.total_value,
        "invested_value": s.invested_value,
        "security_value": s.security_value,
        "reserve_value": s.reserve_value,
        "cashflow_month": s.cashflow_month,
        "contributions": s.contributions,
        "withdrawals": s.withdrawals,
        "comment": s.comment,
    } for s in snapshots]

    peak = 0
    dd_series = []
    for s in snap_payload:
        peak = max(peak, s["total_value"])
        dd = (s["total_value"] / peak - 1) * 100 if peak else 0
        dd_series.append({"month": s["month"], "drawdown": dd})

    settings = {s.key: s.value for s in db.query(Setting).all()}

    return {
        "positions": positions_payload,
        "kpis": {
            "total_current": total_current,
            "total_target": total_target,
            "invested": invested,
            "security": security,
            "reserve": reserve,
            "pl": pl,
            "cashflow_annual": cashflow,
            "cashflow_monthly": cashflow / 12,
            "central_income": central_income,
            "central_yield": central_income / total_target * 100 if total_target else 0,
            "risk_score": risk_score,
            "gold_exposure": gold / total_current * 100 if total_current else 0,
            "deployment_rate": deployed / deployable * 100 if deployable else 0,
            "top3_weight": top3_weight,
            "positions_count": len(positions_payload),
            "missing_yahoo_symbols": len([p for p in positions_payload if p["needs_yahoo_symbol"]]),
        },
        "groups": {
            "by_pocket": group_sum("pocket"),
            "by_asset_class": group_sum("asset_class"),
            "by_currency": group_sum("currency"),
            "by_provider": group_sum("provider"),
            "target_by_pocket": group_target("pocket"),
            "target_by_asset_class": group_target("asset_class"),
        },
        "snapshots": snap_payload,
        "drawdown": dd_series,
        "settings": settings,
        "execution": {
            "now": [{"product": p["product"], "amount": p["phase_now"]} for p in positions_payload if p["phase_now"]],
            "m1": [{"product": p["product"], "amount": p["phase_m1"]} for p in positions_payload if p["phase_m1"]],
            "m2": [{"product": p["product"], "amount": p["phase_m2"]} for p in positions_payload if p["phase_m2"]],
        }
    }

def weighted_avg(items):
    total_weight = sum(safe_float(w) for _, w in items)
    if total_weight == 0:
        return 0
    return sum(safe_float(v) * safe_float(w) for v, w in items) / total_weight

def refresh_prices(db: Session) -> Dict[str, Any]:
    positions = db.query(Position).all()
    updated, failed = [], []
    for p in positions:
        symbol = (p.yahoo_symbol or "").strip()
        if not symbol:
            continue
        try:
            hist = yf.Ticker(symbol).history(period="5d", interval="1d")
            if hist.empty:
                failed.append({"id": p.id, "product": p.product, "symbol": symbol, "reason": "no data"})
                continue
            price = float(hist["Close"].dropna().iloc[-1])
            p.current_price = price
            p.last_price_update = datetime.utcnow().isoformat(timespec="seconds") + "Z"
            updated.append({"id": p.id, "product": p.product, "symbol": symbol, "price": price})
        except Exception as e:
            failed.append({"id": p.id, "product": p.product, "symbol": symbol, "reason": str(e)[:120]})
    db.commit()
    return {"updated": updated, "failed": failed}

def parse_bourse_direct_excel(file_bytes: bytes) -> List[Dict[str, Any]]:
    # First try pandas. Some Bourse Direct XLSX files have odd style XML, so we keep a raw XML fallback.
    try:
        df = pd.read_excel(BytesIO(file_bytes))
        return rows_from_dataframe(df)
    except Exception:
        return rows_from_xlsx_xml(file_bytes)

def rows_from_dataframe(df: pd.DataFrame) -> List[Dict[str, Any]]:
    normalized = {str(c).strip().lower(): c for c in df.columns}
    def col(*names):
        for n in names:
            key = n.lower()
            if key in normalized:
                return normalized[key]
        return None
    name_col = col("Nom", "Valeur", "Produit", "Libellé")
    isin_col = col("ISIN", "Code ISIN")
    price_col = col("Cours", "Prix", "Dernier")
    currency_col = col("Devise")
    qty_col = col("Quantité", "Quantity", "Qté")
    pru_col = col("PRU (EUR)", "PRU", "Prix de revient")
    val_col = col("Valorisation (EUR)", "Valorisation", "Valeur")
    mic_col = col("MIC")
    market_col = col("Marché")
    rows = []
    for _, r in df.iterrows():
        name = str(r.get(name_col, "")).strip() if name_col else ""
        if not name or name.lower() == "nan":
            continue
        qty = safe_float(r.get(qty_col, 0)) if qty_col else 0
        price = safe_float(r.get(price_col, 0)) if price_col else 0
        val = safe_float(r.get(val_col, qty * price)) if val_col else qty * price
        if qty == 0 and val == 0:
            continue
        rows.append(import_position_payload(
            name=name,
            isin=str(r.get(isin_col, "")).strip() if isin_col else "",
            quantity=qty,
            price=price,
            avg_cost=safe_float(r.get(pru_col, price)) if pru_col else price,
            currency=str(r.get(currency_col, "EUR")).strip() if currency_col else "EUR",
            value_eur=val,
            mic=str(r.get(mic_col, "")).strip() if mic_col else "",
            market=str(r.get(market_col, "")).strip() if market_col else "",
        ))
    return rows

def rows_from_xlsx_xml(file_bytes: bytes) -> List[Dict[str, Any]]:
    with ZipFile(BytesIO(file_bytes)) as z:
        sheet_names = [n for n in z.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")]
        if not sheet_names:
            return []
        root = ET.fromstring(z.read(sheet_names[0]))
    ns = {"a": root.tag.split("}")[0].strip("{")}
    raw_rows = []
    for row in root.findall(".//a:sheetData/a:row", ns):
        cells = {}
        for c in row.findall("a:c", ns):
            ref = c.attrib.get("r", "")
            col = re.sub(r"\\d", "", ref)
            v = c.find("a:v", ns)
            is_el = c.find("a:is", ns)
            val = ""
            if v is not None:
                val = v.text or ""
            if is_el is not None:
                val = "".join((t.text or "") for t in is_el.findall(".//a:t", ns))
            cells[col] = val
        if cells:
            raw_rows.append(cells)
    if not raw_rows:
        return []
    headers = raw_rows[0]
    rows = []
    for raw in raw_rows[1:]:
        mapped = {headers.get(k, k): v for k, v in raw.items()}
        name = mapped.get("Nom") or mapped.get("Valeur") or mapped.get("Produit") or ""
        if not name:
            continue
        qty = safe_float(mapped.get("Quantité", 0))
        price = safe_float(mapped.get("Cours", 0))
        val = safe_float(mapped.get("Valorisation (EUR)", qty * price))
        if qty == 0 and val == 0:
            continue
        rows.append(import_position_payload(
            name=name.strip(),
            isin=str(mapped.get("ISIN", "")).strip(),
            quantity=qty,
            price=price,
            avg_cost=safe_float(mapped.get("PRU (EUR)", price)),
            currency=str(mapped.get("Devise", "EUR")).strip(),
            value_eur=val,
            mic=str(mapped.get("MIC", "")).strip(),
            market=str(mapped.get("Marché", "")).strip(),
        ))
    return rows

def import_position_payload(name, isin, quantity, price, avg_cost, currency, value_eur, mic, market):
    yahoo_symbol = guess_yahoo_symbol(name, mic)
    return {
        "pocket": "Portefeuille actions existant",
        "asset_class": "Actions importées",
        "subclass": mic or "Bourse Direct",
        "product": name,
        "isin": isin,
        "ticker": "",
        "yahoo_symbol": yahoo_symbol,
        "currency": currency,
        "platform": "Bourse Direct",
        "provider": market or "Bourse Direct",
        "target_amount": value_eur,
        "target_price": price,
        "target_quantity": quantity,
        "quantity": quantity,
        "avg_cost": avg_cost,
        "current_price": price,
        "prudent_yield": 0,
        "central_yield": 0,
        "high_yield": 0,
        "distribution_frequency": "Variable",
        "expected_cashflow": 0,
        "thesis": "Position importée depuis Bourse Direct. À qualifier manuellement.",
        "main_risk": "Risque action individuel / ticker Yahoo à vérifier.",
        "credit_risk": 0,
        "liquidity_risk": 3,
        "fx_risk": 4 if currency != "EUR" else 0,
        "complexity_risk": 2,
        "drawdown_risk": 7,
        "risk_score": 6,
        "horizon": "À qualifier",
        "conviction": "À qualifier",
        "pilot_status": "À revoir",
        "auto_decision": "À compléter",
        "comment": "Import automatique. Vérifier le Yahoo Symbol avant refresh prix.",
    }

def guess_yahoo_symbol(name: str, mic: str) -> str:
    # Intentionally conservative. Wrong tickers are worse than empty tickers.
    # User should manually fill Yahoo Symbol in UI for reliable refresh.
    return ""

def position_from_payload(payload: Dict[str, Any]) -> Position:
    allowed = {c.name for c in Position.__table__.columns if c.name != "id"}
    data = {}
    for k, v in payload.items():
        if k in allowed:
            if isinstance(getattr(Position, k).type, ()):
                pass
            data[k] = v
    return Position(**data)

def export_positions_excel(db: Session) -> bytes:
    payload = compute_dashboard(db)
    rows = payload["positions"]
    df = pd.DataFrame(rows)
    output = BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="Positions")
        pd.DataFrame(payload["snapshots"]).to_excel(writer, index=False, sheet_name="Snapshots")
        pd.DataFrame([payload["kpis"]]).to_excel(writer, index=False, sheet_name="KPIs")
    output.seek(0)
    return output.read()

def create_snapshot(db: Session, month: str, comment: str = "") -> Snapshot:
    payload = compute_dashboard(db)
    existing = db.query(Snapshot).filter(Snapshot.month == month).first()
    if existing:
        snap = existing
    else:
        snap = Snapshot(month=month)
        db.add(snap)
    snap.total_value = payload["kpis"]["total_current"]
    snap.invested_value = payload["kpis"]["invested"]
    snap.security_value = payload["kpis"]["security"]
    snap.reserve_value = payload["kpis"]["reserve"]
    snap.cashflow_month = payload["kpis"]["cashflow_monthly"]
    snap.comment = comment
    db.commit()
    db.refresh(snap)
    return snap
