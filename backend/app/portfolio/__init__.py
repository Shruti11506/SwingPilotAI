"""Phase 8 — Portfolio & Trade Management engine (pure Python).

Every module here is deterministic and free of FastAPI, Pydantic, SQLAlchemy,
pandas, numpy and yfinance, exactly like app/decision and app/risk. Money is
Decimal, never float, because cash accounting must balance to the paisa. The
PortfolioService fills these from the database (or from memory in a test) and
the engines never fetch or persist, so the accounting is fully unit-testable.

The ledger is the single source of truth: every capital-changing event is a
ledger entry, and portfolio values are DERIVED from the ledger plus open
positions, never stored twice and never computed in the browser.
"""
