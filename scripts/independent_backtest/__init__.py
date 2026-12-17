"""Independent, isolated NIEVE backtest pipeline.

Imports nothing from the production engine (backend/app). It only evaluates
archived forecasts against later in-situ observations and returns NO_EVALUABLE
when compatible pairs do not exist.
"""
SCHEMA_VERSION = "1.0"
