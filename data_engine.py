import streamlit as st
import yfinance as yf
import pandas_ta as ta 
import pandas as pd
import warnings

warnings.filterwarnings('ignore')

st.set_page_config(page_title="ماسح الأسهم السعودي", page_icon="📈", layout="wide")

# 📚 قاموس الأسهم
STOCKS_DICT = {
    '1120.SR': 'الراجحي', '2222.SR': 'أرامكو', '1180.SR': 'الأهلي', '7010.SR': 'STC',
    '2010.SR': 'سابك', '1150.SR': 'الإنماء', '2280.SR': 'المراعي', '7020.SR': 'موبايلي',
    '1140.SR': 'البلاد', '1050.SR': 'السعودي الفرنسي', '1060.SR': 'ساب', '1080.SR': 'العربي',
    '1111.SR': 'تداول', '2020.SR': 'سافكو', '2060.SR': 'التصنيع', '2250.SR': 'المجموعة السعودية',
    '2310.SR': 'سبكيم', '2350.SR': 'كيان', '4001.SR': 'أسواق العثيم', '4002.SR': 'المواساة',
    '4003.SR': 'إكسترا', '4190.SR': 'جرير', '4220.SR': 'إعمار', '4300.SR': 'دار الأركان',
    '5110.SR': 'الكهرباء', '7030.SR': 'زين', '4030.SR': 'البحري', '4050.SR': 'ساسكو',
    '4090.SR': 'طيبة', '4100.SR': 'مكة', '4200.SR': 'الدريس', '6010.SR': 'نادك',
    '2080.SR': 'الغاز', '2140.SR': 'أيان', '2230.SR': 'كيمانول', '3030.SR': 'أسمنت السعودية',
    '3040.SR': 'أسمنت القصيم', '3050.SR': 'أسمنت الجنوبية', '3060.SR': 'أسمنت ينبع', '3080.SR': 'أسمنت الشرقية'
}
TICKERS = list(STOCKS_DICT.keys())

@st.cache_data(ttl=3600)
def fetch_and_calculate(tickers_list):
    data = yf.download(tickers_list, period="max", interval="1d", group_by="ticker", threads=True)
    results = {}
    
    for ticker in tickers_list:
        try:
            df = data[ticker].copy() if len(tickers_list) > 1 else data.copy()
            df = df.dropna()
            
            if df.empty or len(df) < 200:
                continue

            if 'Adj Close' in df.columns:
                df['Close'] = df['Adj Close']

            # المؤشرات الأساسية
            df.ta.ema(length=200, append=True)
            df.ta.bbands(length=20, std=2, append=True)
            df.ta.rsi(length=14, append=True)
            df.ta.macd(append=True)
            
            # 🌟 شروط السيولة والاختراقات الجديدة
            df['Vol_SMA_20'] = df['Volume'].rolling(window=20).mean() # متوسط الفوليوم لـ 20 يوم
            df['High_50'] = df['High'].rolling(window=50).max() # أعلى قمة في آخر 50 يوم

            results[ticker] = df
        except Exception:
            continue
            
    return results

def run_screener(market_data, tolerance_pct):
    screener_results = []

    for ticker, df in market_data.items():
        bbl_col = next((c for c in df.columns if c.startswith('BBL_')), None)
        rsi_col = next((c for c in df.columns if c.startswith('RSI_')), None)
        ema_col = next((c for c in df.columns if c.startswith('EMA_200')), None)
        macd_col = next((c for c in df.columns if c.startswith('MACD_')), None)
        macds_col = next((c for c in df.columns if c.startswith('MACDs_')), None)

        if not all([bbl_col, rsi_col, ema_col, macd_col, macds_col]):
            continue

        latest = df.tail(1).iloc[0]
        
        price = round(latest['Close'], 2)
        ema200 = round(latest[ema_col], 2)
        bbl = round(latest[bbl_col], 2)
        rsi = round(latest[rsi_col], 2)
        macd = latest[macd_col]
        macd_signal = latest[macds_col]
        
        # متغيرات السيولة والقمم
        volume_today = latest['Volume']
        volume_avg = latest['Vol_SMA_20']
        high_50 = latest['High_50']

        # 🎯 اختبار الشروط الـ 6
        cond_ema = price > ema200
        cond_rsi = rsi < 45
        cond_macd = macd > macd_signal
        
        # شرط البولينجر
        if pd.isna(bbl) or bbl == 0:
            cond_bb = False
        else:
            diff_pct = abs(price - bbl) / bbl * 100
            cond_bb = diff_pct <= tolerance_pct

        # شرط السيولة (الفوليوم اليوم أعلى من المتوسط)
        cond_vol = volume_today > volume_avg
        
        # شرط القمة (السعر يبتعد عن قمة 50 يوم بـ 2% أو أقل، أو اخترقها)
        cond_breakout = price >= (high_50 * 0.98)

        # حساب النتيجة من 6
        score = int(cond_ema) + int(cond_rsi) + int(cond_bb) + int(cond_macd) + int(cond_vol) + int(cond_breakout)

        screener_results.append({
            'الرمز': ticker.replace('.SR', ''),
            'الشركة': STOCKS_DICT.get(ticker, 'غير معروف'),
            'السعر': price,
            'فوق EMA 200': '✅' if cond_ema else '❌',
            'RSI < 45': '✅' if cond_rsi else '❌',
            'إيجابية MACD': '✅' if cond_macd else '❌',
            'انفجار فوليوم': '✅' if cond_vol else '❌',  # 🌟 العمود الجديد
            'اختراق قمة': '✅' if cond_breakout else '❌', # 🌟 العمود الجديد
            'قريب من قاع البولينجر': '✅' if cond_bb else '❌',
            'إجمالي الشروط': f"{score} / 6" # التقييم صار من 6
        })

    df_matrix = pd.DataFrame(screener_results)
    if not df_matrix.empty:
        df_matrix = df_matrix.sort_values(by='إجمالي الشروط', ascending=False).reset_index(drop=True)
        
    return df_matrix

st.title("📈 ماسح الأسهم السعودي الذكي (وحش السيولة 🦈)")
st.markdown("تمت إضافة شروط: **انفجار أحجام التداول (الفوليوم)** و **الاقتراب من اختراق قمة 50 يوم**.")

col1, col2 = st.columns([3, 1])
with col1:
    tolerance = st.slider("🎯 حدد نسبة السماحية للقرب من قاع البولينجر (%)", min_value=0.5, max_value=10.0, value=2.0, step=0.5)
with col2:
    run_btn = st.button("🔄 فحص السوق الآن", use_container_width=True)

if run_btn:
    with st.spinner('جاري مسح بيانات السوق وتحليل السيولة...'):
        market_data = fetch_and_calculate(TICKERS)
        
    if market_data:
        final_table = run_screener(market_data, tolerance_pct=tolerance)
        st.success(f"✅ تمت معالجة البيانات بنجاح! أسهم السوق مرتبة حسب قوتها:")
        st.dataframe(final_table, use_container_width=True, hide_index=True)
    else:
        st.error("⚠️ حدث خطأ في جلب البيانات، يرجى المحاولة لاحقاً.")