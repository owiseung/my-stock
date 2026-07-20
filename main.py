import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title="글로벌 주요 주식 대시보드", layout="wide")

# ===== 종목 그룹 정의 =====
STOCK_GROUPS = {
    "🇺🇸 미국 빅테크": {
        "Apple": "AAPL",
        "Microsoft": "MSFT",
        "Alphabet(Google)": "GOOGL",
        "Amazon": "AMZN",
        "NVIDIA": "NVDA",
        "Tesla": "TSLA",
        "Meta": "META",
    },
    "🇰🇷 한국 대표주": {
        "삼성전자": "005930.KS",
        "SK하이닉스": "000660.KS",
        "LG에너지솔루션": "373220.KS",
        "현대차": "005380.KS",
        "NAVER": "035420.KS",
    },
    "🇯🇵 일본 대표주": {
        "Toyota": "7203.T",
        "Sony": "6758.T",
        "SoftBank": "9984.T",
    },
    "🇪🇺 유럽 대표주": {
        "ASML": "ASML.AS",
        "LVMH": "MC.PA",
        "Nestle": "NESN.SW",
        "SAP": "SAP.DE",
    },
    "🇨🇳 중국/홍콩 대표주": {
        "Alibaba": "BABA",
        "Tencent": "0700.HK",
        "JD.com": "JD",
    },
    "📊 주요 지수": {
        "S&P 500": "^GSPC",
        "Nasdaq": "^IXIC",
        "Dow Jones": "^DJI",
        "KOSPI": "^KS11",
        "Nikkei 225": "^N225",
        "Hang Seng": "^HSI",
        "FTSE 100": "^FTSE",
        "DAX": "^GDAXI",
    },
}

st.title("🌍 글로벌 주요 주식 대시보드")
st.caption("Yahoo Finance 데이터 기반 · yfinance + Plotly")

# ===== 사이드바 =====
with st.sidebar:
    st.header("⚙️ 설정")

    selected_group = st.selectbox("종목 그룹 선택", list(STOCK_GROUPS.keys()))
    group_dict = STOCK_GROUPS[selected_group]

    selected_names = st.multiselect(
        "종목 선택 (복수 선택 가능)",
        list(group_dict.keys()),
        default=list(group_dict.keys())[:3],
    )

    custom_ticker = st.text_input(
        "직접 티커 입력 (쉼표로 구분, 예: AAPL,005930.KS)", ""
    )

    period_options = {
        "1개월": "1mo", "3개월": "3mo", "6개월": "6mo",
        "1년": "1y", "2년": "2y", "5년": "5y", "최대": "max",
    }
    selected_period_label = st.selectbox("조회 기간", list(period_options.keys()), index=3)
    period = period_options[selected_period_label]

    interval_options = {"1일": "1d", "1주": "1wk", "1개월": "1mo"}
    selected_interval_label = st.selectbox("데이터 간격", list(interval_options.keys()))
    interval = interval_options[selected_interval_label]

    st.markdown("---")
    st.caption("데이터 출처: Yahoo Finance")

# ===== 티커 목록 구성 =====
tickers = [group_dict[name] for name in selected_names]
ticker_name_map = {v: k for k, v in group_dict.items()}

if custom_ticker.strip():
    custom_list = [t.strip() for t in custom_ticker.split(",") if t.strip()]
    tickers.extend(custom_list)
    for t in custom_list:
        ticker_name_map[t] = t

tickers = list(dict.fromkeys(tickers))  # 중복 제거

if not tickers:
    st.warning("사이드바에서 종목을 하나 이상 선택해주세요.")
    st.stop()


@st.cache_data(ttl=300, show_spinner=False)
def load_data(tickers, period, interval):
    data = yf.download(
        list(tickers),
        period=period,
        interval=interval,
        group_by="ticker",
        auto_adjust=True,
        threads=True,
        progress=False,
    )
    return data


with st.spinner("데이터를 불러오는 중..."):
    raw_data = load_data(tuple(tickers), period, interval)


def get_ticker_df(ticker):
    if isinstance(raw_data.columns, pd.MultiIndex):
        if ticker not in raw_data.columns.get_level_values(0):
            return pd.DataFrame()
        df = raw_data[ticker].copy()
    else:
        df = raw_data.copy()
    return df.dropna(how="all")


# ===== 상단 요약 지표 =====
st.subheader("📌 현재가 요약")
cols = st.columns(len(tickers))
summary_rows = []

for i, ticker in enumerate(tickers):
    df = get_ticker_df(ticker)
    display_name = ticker_name_map.get(ticker, ticker)
    if df.empty or len(df) < 2:
        cols[i].metric(display_name, "N/A")
        continue

    last_price = df["Close"].iloc[-1]
    prev_price = df["Close"].iloc[-2]
    change = last_price - prev_price
    pct_change = (change / prev_price) * 100 if prev_price != 0 else 0

    cols[i].metric(
        label=f"{display_name} ({ticker})",
        value=f"{last_price:,.2f}",
        delta=f"{change:,.2f} ({pct_change:+.2f}%)",
    )

    summary_rows.append({
        "종목명": display_name,
        "티커": ticker,
        "현재가": round(last_price, 2),
        "전일대비": round(change, 2),
        "등락률(%)": round(pct_change, 2),
        "거래량": int(df["Volume"].iloc[-1]) if "Volume" in df.columns else None,
    })

st.markdown("---")

# ===== 탭 구성 =====
tab1, tab2, tab3, tab4 = st.tabs(["📈 가격 추이", "📊 수익률 비교", "🕯️ 캔들차트", "📋 요약 테이블"])

with tab1:
    st.subheader("종목별 가격 추이 (종가 기준)")
    fig = go.Figure()
    for ticker in tickers:
        df = get_ticker_df(ticker)
        if df.empty:
            continue
        fig.add_trace(go.Scatter(
            x=df.index, y=df["Close"], mode="lines",
            name=ticker_name_map.get(ticker, ticker),
        ))
    fig.update_layout(
        height=550, xaxis_title="날짜", yaxis_title="가격",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    st.subheader("정규화 수익률 비교 (시작일 = 100)")
    fig2 = go.Figure()
    for ticker in tickers:
        df = get_ticker_df(ticker)
        if df.empty:
            continue
        normalized = df["Close"] / df["Close"].iloc[0] * 100
        fig2.add_trace(go.Scatter(
            x=df.index, y=normalized, mode="lines",
            name=ticker_name_map.get(ticker, ticker),
        ))
    fig2.add_hline(y=100, line_dash="dash", line_color="gray")
    fig2.update_layout(
        height=550, xaxis_title="날짜", yaxis_title="정규화 지수 (시작=100)",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig2, use_container_width=True)

with tab3:
    st.subheader("캔들스틱 차트")
    candle_ticker = st.selectbox(
        "캔들차트를 볼 종목 선택", tickers,
        format_func=lambda t: f"{ticker_name_map.get(t, t)} ({t})",
    )
    df = get_ticker_df(candle_ticker)
    if not df.empty:
        fig3 = go.Figure(data=[go.Candlestick(
            x=df.index, open=df["Open"], high=df["High"],
            low=df["Low"], close=df["Close"], name=candle_ticker,
        )])
        fig3.update_layout(
            height=500, xaxis_title="날짜", yaxis_title="가격",
            xaxis_rangeslider_visible=False,
        )
        st.plotly_chart(fig3, use_container_width=True)

        fig_vol = go.Figure(data=[go.Bar(x=df.index, y=df["Volume"], name="거래량")])
        fig_vol.update_layout(height=250, xaxis_title="날짜", yaxis_title="거래량")
        st.plotly_chart(fig_vol, use_container_width=True)
    else:
        st.info("데이터가 없습니다.")

with tab4:
    st.subheader("종목 요약 테이블")
    if summary_rows:
        st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)
    else:
        st.info("표시할 데이터가 없습니다.")

st.markdown("---")
st.caption("⚠️ 본 대시보드는 정보 제공 목적이며 투자 조언이 아닙니다. 데이터는 Yahoo Finance에서 제공됩니다.")
