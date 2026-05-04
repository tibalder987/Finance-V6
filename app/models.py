from sqlalchemy import Column, Integer, String, Float, DateTime, Text
from sqlalchemy.sql import func
from app.database import Base

class Position(Base):
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, index=True)
    pocket = Column(String, default="Poche investie")
    asset_class = Column(String, default="Non classé")
    subclass = Column(String, default="")
    product = Column(String, nullable=False)
    isin = Column(String, default="")
    ticker = Column(String, default="")
    yahoo_symbol = Column(String, default="")
    currency = Column(String, default="EUR")
    platform = Column(String, default="Bourse Direct")
    provider = Column(String, default="")
    status = Column(String, default="Actif")

    target_amount = Column(Float, default=0.0)
    target_price = Column(Float, default=0.0)
    target_quantity = Column(Float, default=0.0)

    quantity = Column(Float, default=0.0)
    avg_cost = Column(Float, default=0.0)
    current_price = Column(Float, default=0.0)
    last_price_update = Column(String, default="")

    prudent_yield = Column(Float, default=0.0)
    central_yield = Column(Float, default=0.0)
    high_yield = Column(Float, default=0.0)
    distribution_frequency = Column(String, default="Aucune")
    expected_cashflow = Column(Float, default=0.0)

    thesis = Column(Text, default="")
    main_risk = Column(Text, default="")
    credit_risk = Column(Float, default=0.0)
    liquidity_risk = Column(Float, default=0.0)
    fx_risk = Column(Float, default=0.0)
    complexity_risk = Column(Float, default=0.0)
    drawdown_risk = Column(Float, default=0.0)
    risk_score = Column(Float, default=0.0)

    horizon = Column(String, default="6-12 mois")
    conviction = Column(String, default="Moyenne")
    pilot_status = Column(String, default="Conserver")
    auto_decision = Column(String, default="Conserver")
    reinforce_trigger = Column(Text, default="")
    reduce_trigger = Column(Text, default="")
    review_date = Column(String, default="")
    comment = Column(Text, default="")

    phase_now = Column(Float, default=0.0)
    phase_m1 = Column(Float, default=0.0)
    phase_m2 = Column(Float, default=0.0)
    execution_status = Column(String, default="À exécuter")

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(String, default="")
    type = Column(String, default="Achat")
    position_id = Column(Integer, default=0)
    product = Column(String, default="")
    ticker = Column(String, default="")
    quantity = Column(Float, default=0.0)
    price = Column(Float, default=0.0)
    fees = Column(Float, default=0.0)
    amount = Column(Float, default=0.0)
    platform = Column(String, default="Bourse Direct")
    comment = Column(Text, default="")

class CashFlow(Base):
    __tablename__ = "cashflows"

    id = Column(Integer, primary_key=True, index=True)
    expected_date = Column(String, default="")
    received_date = Column(String, default="")
    product = Column(String, default="")
    type = Column(String, default="Distribution")
    expected_amount = Column(Float, default=0.0)
    received_amount = Column(Float, default=0.0)
    status = Column(String, default="Attendu")
    comment = Column(Text, default="")

class Snapshot(Base):
    __tablename__ = "snapshots"

    id = Column(Integer, primary_key=True, index=True)
    month = Column(String, unique=True, index=True)
    total_value = Column(Float, default=0.0)
    invested_value = Column(Float, default=0.0)
    security_value = Column(Float, default=0.0)
    reserve_value = Column(Float, default=0.0)
    cashflow_month = Column(Float, default=0.0)
    contributions = Column(Float, default=0.0)
    withdrawals = Column(Float, default=0.0)
    comment = Column(Text, default="")

class Setting(Base):
    __tablename__ = "settings"

    key = Column(String, primary_key=True)
    value = Column(Text, default="")
