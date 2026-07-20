import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="AI반도체 전문 분석", page_icon="🤖", layout="wide")

# ============ 종목 정의 ============
AI_SEMI_STOCKS = {
    "NVIDIA": "NVDA",
    "AMD": "AMD",
    "Intel": "INTC",
    "TSMC": "TSM",
    "ASML": "ASML",
    "Broadcom": "AVGO",
    "Qualcomm": "QCOM",
    "Micron": "MU",
    "Marvell": "MRVL",
    "Arm Holdings": "ARM",
    "Applied Materials": "AMAT",
    "Lam Research": "LRCX",
    "KLA": "KLAC",
    "Texas Instruments": "TXN",
    "SK하이닉스": "000660.KS",
    "삼성전자": "005930.KS",
}

BENCHMARKS = {
    "필라델피아 반도체 ETF (SOXX)": "SOXX",
    "S&P 500": "^GSPC",
    "나스닥100": "^NDX",
}

st.title("🤖 AI 반도체 전문 분석 대시보드")
st.caption("NVIDIA, AMD, TSMC, ASML 등 AI 반도체 밸류체인 핵심 종목 심층 분석 · Yahoo Finance 기반")

# ============ 사이드바 ============
with st.sidebar:
    st.header("⚙️ 분석 설정")
    default_selection = ["NVIDIA", "AMD", "TSMC", "Broadcom", "ASML", "SK하이닉스"]
    selected_names = st.multiselect(
        "분석할 AI반도체 종목",
        list(AI_SEMI_STOCKS.keys()),
        default=default_selection,
    )
    benchmark_label = st.selectbox("비교 벤치마크", list(BENCHMARKS.keys()))
    benchmark_ticker = BENCHMARKS[benchmark_label]

    period_options = {"3개월": "3mo", "6개월": "6mo", "1년": "1y", "2년": "2y", "5년": "5y"}
    period_label = st.selectbox("분석 기간", list(period_options.keys()), index=2)
    period = period_options[period_label]

    st.markdown("---")
    st.caption("데이터 출처: Yahoo Finance · 투자 참고용, 투자 권유 아님")

if not selected_names:
    st.warning("사이드바에서 종목을 하나 이상 선택해주세요.")
    st.stop()

tickers = [AI_SEMI_STOCKS[name] for name in selected_names]
ticker_name_map = {v: k for k, v in AI_SEMI_STOCKS.items()}


# ============ 데이터 로딩 함수 ============
@st.cache_data(ttl=600, show_spinner=False)
def load_price_history(tickers, benchmark, period):
    all_tickers = list(dict.fromkeys(list(tickers) + [benchmark]))
    data = yf.download(
        all_tickers, period=period, interval="1d",
        group_by="ticker", auto_adjust=True, threads=True, progress=False,
    )
    return data


@st.cache_data(ttl=1800, show_spinner=False)
def load_info(ticker):
    try:
        info = yf.Ticker(ticker).info
        return info if info else {}
    except Exception:
        return {}


@st.cache_data(ttl=1800, show_spinner=False)
def load_financials(ticker):
    try:
        t = yf.Ticker(ticker)
        fin = t.financials
        if fin is None or fin.empty:
            fin = t.get_income_stmt()
        return fin
    except Exception:
        return pd.DataFrame()


def get_df(data, ticker):
    try:
        if isinstance(data.columns, pd.MultiIndex):
            if ticker not in data.columns.get_level_values(0):
                return pd.DataFrame()
            df = data[ticker].copy()
        else:
            df = data.copy()
        return df.dropna(how="all")
    except Exception:
        return pd.DataFrame()


def format_market_cap(value, ticker):
    if not value:
        return "N/A"
    if ticker.endswith(".KS") or ticker.endswith(".KQ"):
        return f"{value/1e8:,.0f}억원"
    if value >= 1e12:
        return f"${value/1e12:,.2f}T"
    return f"${value/1e9:,.2f}B"


def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


with st.spinner("데이터를 불러오는 중..."):
    price_data = load_price_history(tuple(tickers), benchmark_ticker, period)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 종합 개요", "💰 밸류에이션 비교", "📈 기술적 분석", "🔗 상관관계 & 베타", "🏭 재무 스냅샷"
])

# ---------- TAB 1: 종합 개요 ----------
with tab1:
    st.subheader("종목별 현재가 및 핵심 지표")
    rows = []
    for ticker in tickers:
        name = ticker_name_map[ticker]
        df = get_df(price_data, ticker)
        info = load_info(ticker)
        if df.empty or len(df) < 2:
            continue

        last_price = df["Close"].iloc[-1]
        prev_price = df["Close"].iloc[-2]
        change_pct = (last_price - prev_price) / prev_price * 100
        high_p = df["High"].max()
        low_p = df["Low"].min()
        position_pct = (last_price - low_p) / (high_p - low_p) * 100 if high_p != low_p else 50

        rows.append({
            "종목명": name,
            "티커": ticker,
            "현재가": round(last_price, 2),
            "등락률(%)": round(change_pct, 2),
            "시가총액": format_market_cap(info.get("marketCap"), ticker),
            "PER": round(info.get("trailingPE"), 2) if info.get("trailingPE") else None,
            "Forward PER": round(info.get("forwardPE"), 2) if info.get("forwardPE") else None,
            "매출성장률(%)": round(info.get("revenueGrowth") * 100, 2) if info.get("revenueGrowth") else None,
            "영업이익률(%)": round(info.get("operatingMargins") * 100, 2) if info.get("operatingMargins") else None,
            "기간내 위치(%)": round(position_pct, 1),
        })

    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("표시할 데이터가 없습니다.")

    st.markdown("---")
    st.subheader(f"정규화 주가 추이 비교 (시작일=100, 벤치마크: {benchmark_label})")

    fig = go.Figure()
    for ticker in tickers:
        df = get_df(price_data, ticker)
        if df.empty:
            continue
        norm = df["Close"] / df["Close"].iloc[0] * 100
        fig.add_trace(go.Scatter(x=df.index, y=norm, mode="lines", name=ticker_name_map[ticker]))

    bench_df = get_df(price_data, benchmark_ticker)
    if not bench_df.empty:
        norm_bench = bench_df["Close"] / bench_df["Close"].iloc[0] * 100
        fig.add_trace(go.Scatter(
            x=bench_df.index, y=norm_bench, mode="lines", name=f"{benchmark_label} (벤치마크)",
            line=dict(dash="dash", color="gray", width=2),
        ))
    fig.add_hline(y=100, line_dash="dot", line_color="lightgray")
    fig.update_layout(height=550, xaxis_title="날짜", yaxis_title="정규화 지수", hovermode="x unified",
                       legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    st.plotly_chart(fig, use_container_width=True)


# ---------- TAB 2: 밸류에이션 비교 ----------
with tab2:
    st.subheader("밸류에이션 지표 비교")
    val_rows = []
    for ticker in tickers:
        info = load_info(ticker)
        val_rows.append({
            "종목명": ticker_name_map[ticker],
            "PER": info.get("trailingPE"),
            "Forward PER": info.get("forwardPE"),
            "PSR": info.get("priceToSalesTrailing12Months"),
            "PBR": info.get("priceToBook"),
            "PEG": info.get("pegRatio") or info.get("trailingPegRatio"),
        })
    val_df = pd.DataFrame(val_rows)
    for col in ["PER", "Forward PER", "PSR", "PBR", "PEG"]:
        val_df[col] = pd.to_numeric(val_df[col], errors="coerce")

    col1, col2 = st.columns(2)
    with col1:
        fig_per = go.Figure(go.Bar(x=val_df["종목명"], y=val_df["PER"], marker_color="#4C78A8",
                                    text=val_df["PER"].round(1), textposition="outside"))
        fig_per.update_layout(height=400, title="PER (주가수익비율) 비교", yaxis_title="배")
        st.plotly_chart(fig_per, use_container_width=True)
    with col2:
        fig_psr = go.Figure(go.Bar(x=val_df["종목명"], y=val_df["PSR"], marker_color="#F58518",
                                    text=val_df["PSR"].round(1), textposition="outside"))
        fig_psr.update_layout(height=400, title="PSR (주가매출비율) 비교", yaxis_title="배")
        st.plotly_chart(fig_psr, use_container_width=True)

    col3, col4 = st.columns(2)
    with col3:
        fig_pbr = go.Figure(go.Bar(x=val_df["종목명"], y=val_df["PBR"], marker_color="#54A24B",
                                    text=val_df["PBR"].round(1), textposition="outside"))
        fig_pbr.update_layout(height=400, title="PBR (주가순자산비율) 비교", yaxis_title="배")
        st.plotly_chart(fig_pbr, use_container_width=True)
    with col4:
        fig_peg = go.Figure(go.Bar(x=val_df["종목명"], y=val_df["PEG"], marker_color="#B279A2",
                                    text=val_df["PEG"].round(2), textposition="outside"))
        fig_peg.update_layout(height=400, title="PEG (성장 대비 PER) 비교", yaxis_title="배")
        st.plotly_chart(fig_peg, use_container_width=True)

    st.caption("💡 PEG < 1이면 성장성 대비 저평가로 해석되는 경우가 많습니다 (참고용).")


# ---------- TAB 3: 기술적 분석 ----------
with tab3:
    st.subheader("개별 종목 기술적 분석")
    target_ticker = st.selectbox("종목 선택", tickers,
                                  format_func=lambda t: f"{ticker_name_map[t]} ({t})", key="tech_select")
    df = get_df(price_data, target_ticker)

    if not df.empty:
        df["MA20"] = df["Close"].rolling(20).mean()
        df["MA60"] = df["Close"].rolling(60).mean()
        df["RSI"] = calculate_rsi(df["Close"])

        fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.55, 0.2, 0.25],
                             vertical_spacing=0.03,
                             subplot_titles=("가격 & 이동평균선", "거래량", "RSI (14일)"))

        fig.add_trace(go.Candlestick(x=df.index, open=df["Open"], high=df["High"],
                                      low=df["Low"], close=df["Close"], name=target_ticker), row=1, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df["MA20"], name="MA20", line=dict(color="orange", width=1.3)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df["MA60"], name="MA60", line=dict(color="blue", width=1.3)), row=1, col=1)
        fig.add_trace(go.Bar(x=df.index, y=df["Volume"], name="거래량", marker_color="lightgray"), row=2, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df["RSI"], name="RSI", line=dict(color="purple")), row=3, col=1)
        fig.add_hline(y=70, line_dash="dash", line_color="red", row=3, col=1)
        fig.add_hline(y=30, line_dash="dash", line_color="green", row=3, col=1)

        fig.update_layout(height=800, xaxis_rangeslider_visible=False,
                           legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
        st.plotly_chart(fig, use_container_width=True)

        last_rsi = df["RSI"].iloc[-1]
        if pd.notna(last_rsi):
            if last_rsi >= 70:
                st.warning(f"현재 RSI: {last_rsi:.1f} → 과매수 구간으로 해석될 수 있습니다.")
            elif last_rsi <= 30:
                st.info(f"현재 RSI: {last_rsi:.1f} → 과매도 구간으로 해석될 수 있습니다.")
            else:
                st.success(f"현재 RSI: {last_rsi:.1f} → 중립 구간입니다.")
    else:
        st.info("데이터가 없습니다.")


# ---------- TAB 4: 상관관계 & 베타 ----------
with tab4:
    st.subheader("종목 간 수익률 상관관계")
    returns_dict = {}
    for ticker in tickers:
        df = get_df(price_data, ticker)
        if not df.empty:
            returns_dict[ticker_name_map[ticker]] = df["Close"].pct_change()

    if returns_dict:
        returns_df = pd.DataFrame(returns_dict).dropna()
        corr = returns_df.corr()
        fig_corr = go.Figure(data=go.Heatmap(
            z=corr.values, x=corr.columns, y=corr.columns,
            colorscale="RdBu", zmid=0, zmin=-1, zmax=1,
            text=corr.round(2).values, texttemplate="%{text}",
        ))
        fig_corr.update_layout(height=500, title="일간 수익률 상관계수")
        st.plotly_chart(fig_corr, use_container_width=True)

    st.markdown("---")
    st.subheader(f"벤치마크 대비 베타 ({benchmark_label})")
    bench_df = get_df(price_data, benchmark_ticker)
    if not bench_df.empty:
        bench_returns = bench_df["Close"].pct_change().dropna()
        beta_rows = []
        for ticker in tickers:
            df = get_df(price_data, ticker)
            if df.empty:
                continue
            stock_returns = df["Close"].pct_change().dropna()
            joined = pd.concat([stock_returns, bench_returns], axis=1, join="inner")
            joined.columns = ["stock", "bench"]
            beta = None
            if len(joined) > 10 and joined["bench"].var() != 0:
                beta = joined["stock"].cov(joined["bench"]) / joined["bench"].var()
            beta_rows.append({"종목명": ticker_name_map[ticker], "베타": round(beta, 2) if beta else None})

        beta_df = pd.DataFrame(beta_rows)
        fig_beta = go.Figure(go.Bar(x=beta_df["종목명"], y=beta_df["베타"], marker_color="#E45756",
                                     text=beta_df["베타"], textposition="outside"))
        fig_beta.add_hline(y=1, line_dash="dash", line_color="gray", annotation_text="베타=1")
        fig_beta.update_layout(height=450, yaxis_title="베타")
        st.plotly_chart(fig_beta, use_container_width=True)
        st.caption("💡 베타 > 1: 벤치마크보다 변동성이 큼 · 베타 < 1: 변동성이 작음")


# ---------- TAB 5: 재무 스냅샷 ----------
with tab5:
    st.subheader("재무 스냅샷")
    fin_ticker = st.selectbox("종목 선택", tickers,
                               format_func=lambda t: f"{ticker_name_map[t]} ({t})", key="fin_select")
    fin = load_financials(fin_ticker)

    if fin is not None and not fin.empty:
        fin_t = fin.T
        fin_t.index = pd.to_datetime(fin_t.index).strftime("%Y-%m")
        fin_t = fin_t.sort_index()

        revenue_row = next((c for c in ["Total Revenue", "TotalRevenue"] if c in fin_t.columns), None)
        gross_row = next((c for c in ["Gross Profit", "GrossProfit"] if c in fin_t.columns), None)
        net_row = next((c for c in ["Net Income", "NetIncome"] if c in fin_t.columns), None)

        if revenue_row:
            fig_rev = go.Figure()
            fig_rev.add_trace(go.Bar(x=fin_t.index, y=fin_t[revenue_row], name="매출액", marker_color="#4C78A8"))
            if net_row:
                fig_rev.add_trace(go.Bar(x=fin_t.index, y=fin_t[net_row], name="순이익", marker_color="#54A24B"))
            fig_rev.update_layout(height=450, barmode="group",
                                   title=f"{ticker_name_map[fin_ticker]} 매출 & 순이익 추이", yaxis_title="금액")
            st.plotly_chart(fig_rev, use_container_width=True)

        if revenue_row and gross_row:
            margin = fin_t[gross_row] / fin_t[revenue_row] * 100
            fig_margin = go.Figure(go.Scatter(x=fin_t.index, y=margin, mode="lines+markers", name="매출총이익률"))
            fig_margin.update_layout(height=350, title="매출총이익률 추이 (%)", yaxis_title="%")
            st.plotly_chart(fig_margin, use_container_width=True)

        with st.expander("📋 원본 재무 데이터 보기"):
            st.dataframe(fin_t, use_container_width=True)
    else:
        st.info("해당 종목의 재무 데이터를 가져올 수 없습니다. (일부 종목은 Yahoo Finance에서 재무제표를 제공하지 않을 수 있습니다)")

st.markdown("---")
st.caption("⚠️ 본 페이지는 정보 제공 목적이며 투자 조언이 아닙니다. 데이터 출처: Yahoo Finance")
