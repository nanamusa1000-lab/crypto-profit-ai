import streamlit as st
import pandas as pd
import numpy as np
import requests
from datetime import datetime, timezone

st.set_page_config(page_title="Crypto Profit AI 2.0", page_icon="₿", layout="wide")
API="https://data-api.binance.vision"
SYMBOL="BTCUSDT"

st.title("₿ Crypto Profit AI")
st.caption("Versión 2.0 · Plataforma web · BTC/USDT Spot · Laboratorio de estrategias")

@st.cache_data(ttl=60)
def candles(interval, limit):
    url=f"{API}/api/v3/klines"
    r=requests.get(url,params={"symbol":SYMBOL,"interval":interval,"limit":limit},timeout=15)
    r.raise_for_status()
    cols=["open_time","open","high","low","close","volume","close_time","quote_volume",
          "trades","taker_buy_base","taker_buy_quote","ignore"]
    d=pd.DataFrame(r.json(),columns=cols)
    for c in ["open","high","low","close","volume"]:
        d[c]=pd.to_numeric(d[c],errors="coerce")
    d["time"]=pd.to_datetime(d.open_time,unit="ms",utc=True)
    return d.dropna().reset_index(drop=True)

def add_indicators(d, fast=20, slow=50, rsi_n=14, atr_n=14):
    x=d.copy()
    x["ema_fast"]=x.close.ewm(span=fast,adjust=False).mean()
    x["ema_slow"]=x.close.ewm(span=slow,adjust=False).mean()
    delta=x.close.diff()
    up=delta.clip(lower=0).ewm(alpha=1/rsi_n,adjust=False).mean()
    dn=(-delta.clip(upper=0)).ewm(alpha=1/rsi_n,adjust=False).mean()
    x["rsi"]=100-100/(1+up/dn.replace(0,np.nan))
    tr=pd.concat([x.high-x.low,(x.high-x.close.shift()).abs(),
                  (x.low-x.close.shift()).abs()],axis=1).max(axis=1)
    x["atr"]=tr.rolling(atr_n).mean()
    return x

def backtest(d, initial, risk_pct, fee_pct, fast, slow, stop_atr, reward_r):
    x=add_indicators(d,fast,slow).dropna().reset_index(drop=True)
    cash=float(initial); qty=0.0; entry=stop=target=None
    equity_rows=[]; trades=[]; peak=initial; max_dd=0.0
    for i in range(1,len(x)):
        row=x.iloc[i]; prev=x.iloc[i-1]
        price=float(row.close)
        # Evaluate exits on current candle close for this bar-level MVP.
        if qty>0:
            reason=None
            if float(row.low)<=stop: reason="Stop loss"
            elif float(row.high)>=target: reason="Take profit"
            elif row.ema_fast < row.ema_slow: reason="Trend reversal"
            if reason:
                # Conservative intrabar assumption: if both stop and target touched, stop wins.
                fill=stop if reason=="Stop loss" else target if reason=="Take profit" else price
                proceeds=qty*fill*(1-fee_pct/100)
                pnl=proceeds-qty*entry
                cash+=proceeds
                trades.append({"time":row.time,"side":"SELL","price":fill,"qty":qty,
                               "pnl":pnl,"reason":reason})
                qty=0.0; entry=stop=target=None
        # Entry: trend + reclaim fast EMA + RSI filter.
        buy=(row.ema_fast>row.ema_slow and prev.close<=prev.ema_fast
             and row.close>row.ema_fast and 45<=row.rsi<=68)
        if qty==0 and buy:
            dist=max(float(row.atr)*stop_atr,price*0.003)
            risk_cash=cash*risk_pct/100
            q_risk=risk_cash/dist
            q_cash=(cash*0.95)/(price*(1+fee_pct/100))
            q=min(q_risk,q_cash)
            cost=q*price*(1+fee_pct/100)
            if q>0 and cost<=cash:
                cash-=cost; qty=q; entry=price
                stop=price-dist; target=price+dist*reward_r
                trades.append({"time":row.time,"side":"BUY","price":price,"qty":qty,
                               "pnl":0.0,"reason":"EMA reclaim + RSI"})
        equity=cash+qty*price
        peak=max(peak,equity)
        max_dd=max(max_dd,(peak-equity)/peak*100 if peak else 0)
        equity_rows.append({"time":row.time,"equity":equity,"close":price})
    # Mark open position to market; do not force-close it.
    if len(x):
        last=float(x.iloc[-1].close)
        final=cash+qty*last
    else: final=initial
    t=pd.DataFrame(trades)
    sells=t[t.side=="SELL"] if len(t) else pd.DataFrame()
    wins=int((sells.pnl>0).sum()) if len(sells) else 0
    losses=int((sells.pnl<=0).sum()) if len(sells) else 0
    gross_profit=float(sells.loc[sells.pnl>0,"pnl"].sum()) if len(sells) else 0
    gross_loss=abs(float(sells.loc[sells.pnl<0,"pnl"].sum())) if len(sells) else 0
    pf=gross_profit/gross_loss if gross_loss>0 else (float("inf") if gross_profit>0 else 0)
    metrics={"final":final,"net":final-initial,"return_pct":(final/initial-1)*100,
             "max_dd":max_dd,"closed_trades":len(sells),
             "win_rate":wins/len(sells)*100 if len(sells) else 0,
             "profit_factor":pf,"wins":wins,"losses":losses}
    return pd.DataFrame(equity_rows),t,metrics

with st.sidebar:
    st.header("Parámetros")
    interval=st.selectbox("Temporalidad",["5m","15m","1h","4h"],index=1)
    limit=st.select_slider("Velas históricas",options=[300,500,750,1000],value=500)
    initial=st.number_input("Capital inicial (USDT)",100.0,500.0,250.0,25.0)
    risk=st.slider("Riesgo por operación (%)",0.1,1.0,0.5,0.1)
    fee=st.number_input("Comisión estimada por lado (%)",0.0,1.0,0.1,0.01,format="%.2f")
    fast=st.slider("EMA rápida",5,40,20)
    slow=st.slider("EMA lenta",30,150,50)
    stop_atr=st.slider("Stop (ATR)",0.5,3.0,1.5,0.1)
    reward=st.slider("Objetivo riesgo/beneficio",1.0,4.0,2.0,0.25)
    st.caption("El backtest es educativo y no garantiza resultados futuros.")

tab1,tab2,tab3=st.tabs(["Mercado y señales","Backtesting","Riesgo y metodología"])

try:
    raw=candles(interval,limit)
    # Exclude currently forming candle
    raw=raw.iloc[:-1].copy()
    ind=add_indicators(raw,fast,slow)
    latest=ind.iloc[-1]
    with tab1:
        a,b,c,dcol=st.columns(4)
        a.metric("BTC/USDT",f"${latest.close:,.2f}")
        b.metric("RSI 14",f"{latest.rsi:.1f}")
        c.metric(f"EMA {fast}",f"${latest.ema_fast:,.2f}")
        dcol.metric(f"EMA {slow}",f"${latest.ema_slow:,.2f}")
        buy=(latest.ema_fast>latest.ema_slow and ind.iloc[-2].close<=ind.iloc[-2].ema_fast
             and latest.close>latest.ema_fast and 45<=latest.rsi<=68)
        if buy:
            st.success("Señal técnica de compra detectada. Solo informativa; no se envían órdenes.")
        else:
            st.info("Sin señal de compra confirmada. El sistema permanece en espera.")
        st.subheader("BTC/USDT y medias móviles")
        st.line_chart(ind.set_index("time")[["close","ema_fast","ema_slow"]])
        st.subheader("Volumen")
        st.bar_chart(ind.set_index("time")[["volume"]])
    with tab2:
        st.subheader("Prueba histórica de estrategia")
        eq,trades,m=backtest(raw,initial,risk,fee,fast,slow,stop_atr,reward)
        k1,k2,k3,k4=st.columns(4)
        k1.metric("Patrimonio final",f"{m['final']:.2f} USDT",f"{m['net']:+.2f}")
        k2.metric("Rentabilidad",f"{m['return_pct']:.2f}%")
        k3.metric("Drawdown máximo",f"{m['max_dd']:.2f}%")
        k4.metric("Operaciones cerradas",str(m["closed_trades"]))
        k5,k6,k7=st.columns(3)
        k5.metric("Acierto",f"{m['win_rate']:.1f}%")
        k6.metric("Profit factor", "∞" if m["profit_factor"]==float("inf") else f"{m['profit_factor']:.2f}")
        k7.metric("Ganadoras / perdedoras",f"{m['wins']} / {m['losses']}")
        st.line_chart(eq.set_index("time")[["equity"]])
        st.caption("El backtest usa velas OHLC. Si stop y objetivo se tocan en la misma vela, asume stop primero. Incluye comisión estimada, pero no modela perfectamente spread, deslizamiento, latencia ni ejecución parcial.")
        if len(trades):
            st.dataframe(trades,use_container_width=True)
            st.download_button("Descargar operaciones CSV",trades.to_csv(index=False).encode("utf-8"),
                               "crypto_profit_ai_trades.csv","text/csv")
        else:
            st.warning("No se generaron operaciones en el período seleccionado.")
    with tab3:
        st.subheader("Protecciones configuradas")
        st.write(f"- Mercado: **{SYMBOL} Spot**")
        st.write(f"- Riesgo presupuestado por operación: **{risk:.2f}%** del saldo disponible.")
        st.write(f"- Comisión modelada: **{fee:.2f}% por lado**.")
        st.write("- Sin apalancamiento, margen ni retiros.")
        st.write("- No se envían órdenes reales ni se solicitan claves API.")
        st.subheader("Cómo interpretar resultados")
        st.write("Una estrategia no debe pasar a dinero real solo por mostrar rentabilidad en un único backtest. Debe validarse fuera de muestra, con distintos regímenes de mercado y simulación en tiempo real.")
        st.warning("Este panel no es asesoría financiera. Las criptomonedas pueden provocar pérdidas. Un backtest es una simulación histórica, no una promesa.")
except Exception as e:
    st.error(f"No fue posible obtener datos públicos de Binance: {e}")
    st.info("Reintenta más tarde. Verifica conexión a internet y disponibilidad regional del endpoint.")
st.caption("Crypto Profit AI 2.0 · Datos públicos de mercado · " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
