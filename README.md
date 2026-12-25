# Crypto Profit AI 2.0 — Web MVP

Aplicación web en Streamlit para BTC/USDT Spot. Incluye:
- Panel de mercado con datos públicos de Binance.
- Indicadores EMA, RSI y volumen.
- Backtest de estrategia EMA + RSI.
- Comisiones configurables, stop ATR y objetivo riesgo/beneficio.
- Métricas: rentabilidad, drawdown, tasa de acierto y profit factor.
- Exportación CSV de operaciones.

## Ejecutar localmente
Python 3.10 o superior:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Publicar como web
Puedes desplegar en Streamlit Community Cloud:
1. Crea un repositorio GitHub y sube `app.py` y `requirements.txt`.
2. Entra a https://share.streamlit.io/ e inicia sesión.
3. Selecciona el repositorio, rama y `app.py`.
4. Despliega. La URL resultante será accesible desde navegador.

No incluyas claves API en el repositorio.

## Limitaciones
- No ejecuta órdenes reales ni corre un bot 24/7.
- El backtest con velas OHLC simplifica la ejecución y el deslizamiento.
- El historial está limitado por la API pública y el número de velas seleccionado.
- No hay optimización automática exhaustiva todavía; los parámetros son ajustables manualmente.
- No se garantiza rentabilidad.

## Antes de operar con dinero real
Implementar y probar un servicio persistente, almacenamiento, control de duplicados, validación de órdenes, monitorización, gestión segura de secretos, testnet y pruebas fuera de muestra. En una integración futura, restringir la API a lectura y trading Spot; desactivar retiros.
