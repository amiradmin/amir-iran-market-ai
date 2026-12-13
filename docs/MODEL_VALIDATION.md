# Model validation

All model families and forecast horizons are `NOT_READY`. The current daily indicators are deterministic research features.

Future model adapters for Kronos, ARIMA, Kalman Filter, XGBoost, LightGBM, LSTM, GRU and ensembles will use a common versioned issue contract. The record requires instrument, horizon, as-of data reference, issue and expiry times, return and range, and uncertainty if calibrated. Supported horizons require evidence independently, from 15, 30 and 60 minutes and session close to next one, three and five sessions.

Freeze each model and preprocessing pipeline before its holdout. Compare it with naive and statistical baselines and record outcomes only after the target horizon. Evaluate directional accuracy, forecast error, realized interval coverage and calibrated probability metrics where relevant. Model agreement cannot stand in for calibration. A positive forecast cannot override a stop or portfolio risk limit.
