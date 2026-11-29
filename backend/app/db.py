"""Database — SQLAlchemy. Postgres via DATABASE_URL, else SQLite fallback
at backend/data/egx.db. Tables: prices, signals, model_runs, alerts."""
from __future__ import annotations

import os

from sqlalchemy import (Column, DateTime, Float, Integer, String, Text,
                        create_engine)
from sqlalchemy.orm import declarative_base, sessionmaker

here = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SQLITE = os.path.join(here, "..", "data", "egx.db")
DATABASE_URL = os.environ.get("DATABASE_URL") or f"sqlite:///{os.path.abspath(DEFAULT_SQLITE)}"

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class Price(Base):
    __tablename__ = "prices"
    id = Column(Integer, primary_key=True)
    ticker = Column(String(20), index=True, nullable=False)
    date = Column(DateTime, index=True, nullable=False)
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(Float)


class Signal(Base):
    __tablename__ = "signals"
    id = Column(Integer, primary_key=True)
    ticker = Column(String(20), index=True, nullable=False)
    date = Column(DateTime, nullable=False)
    model = Column(String(50))
    confidence = Column(Float)
    entry = Column(Float)
    target = Column(Float)
    stop_loss = Column(Float)
    reason_ar = Column(Text)
    backtest_sharpe = Column(Float)
    backtest_hit_rate = Column(Float)
    backtest_max_dd = Column(Float)
    backtest_n_trades = Column(Integer)


class ModelRun(Base):
    __tablename__ = "model_runs"
    id = Column(Integer, primary_key=True)
    version = Column(String(50))
    model = Column(String(50))
    date = Column(DateTime)
    sharpe = Column(Float)
    hit_rate = Column(Float)
    max_drawdown = Column(Float)
    metrics_json = Column(Text)


class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True)
    ticker = Column(String(20), index=True)
    kind = Column(String(20))  # entry | target | stop | anomaly
    message_ar = Column(Text)
    date = Column(DateTime)
    triggered = Column(Integer, default=0)


def init_db() -> None:
    os.makedirs(os.path.dirname(os.path.abspath(DEFAULT_SQLITE)), exist_ok=True)
    Base.metadata.create_all(bind=engine)


def save_prices(ticker: str, df) -> int:
    """Upsert daily rows for one ticker. Returns rows written."""
    import pandas as pd

    init_db()
    n = 0
    with SessionLocal() as s:
        for date, row in df.iterrows():
            existing = s.query(Price).filter_by(ticker=ticker, date=pd.to_datetime(date).to_pydatetime()).first()
            vals = dict(open=float(row["open"]), high=float(row["high"]), low=float(row["low"]),
                        close=float(row["close"]), volume=float(row.get("volume", 0) or 0))
            if existing:
                for k, v in vals.items():
                    setattr(existing, k, v)
            else:
                s.add(Price(ticker=ticker, date=pd.to_datetime(date).to_pydatetime(), **vals))
                n += 1
        s.commit()
    return n
