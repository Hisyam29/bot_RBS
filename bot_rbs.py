import yfinance as yf
import pandas as pd
import numpy as np
import requests
import os

# =========================
# CONFIG
# =========================
TOKEN = "8265694791:AAHElCfxfPoB40pZe5yv9tvVcQEIFIAQUAw"
CHAT_IDS = [
    "1280847575",  # kamu
]

INTERVAL = "1d"
PERIOD = "60d"

# Filter Likuiditas Historis minimal Rp 2 Miliar agar aman dari saham sepi
MIN_AVG_VALUE = 2_000_000_000  

# =========================
# TELEGRAM
# =========================
def send_telegram(message):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    
    for chat_id in CHAT_IDS:
        data = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "Markdown"
        }
        try:
            res = requests.post(url, data=data)
            print(f"Telegram ke {chat_id}:", res.text)
        except Exception as e:
            print(f"Gagal kirim ke {chat_id}:", e)

# =========================
# LOAD SAHAM DARI EXCEL
# =========================
def load_symbols():
    df = pd.read_excel(r"C:\Users\Hisyam\OneDrive\Documents\Coding\saham.xlsx")

    print("KOLOM TERDETEKSI:", df.columns)

    symbols = df["Kode"].tolist()
    symbols = [str(s).strip().upper() for s in symbols if str(s) != 'nan']
    symbols = [s + ".JK" for s in symbols]

    print("TOTAL SAHAM DI-SCAN:", len(symbols))
    return symbols

# =========================
# GET DATA
# =========================
def get_data(symbol):
    df = yf.download(symbol, period=PERIOD, interval=INTERVAL, progress=False)

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df.dropna(inplace=True)
    return df

# ==============================================================================
# ENGINE DETEKSI RESISTANCE BECOME SUPPORT (RBS / BREAKOUT & RETEST)
# ==============================================================================
def check_rbs_pattern(df):
    if len(df) < 30:
        return False, {}

    # 1. BENTENG LIKUIDITAS HISTORIS (Rata-rata transaksi minimal 2 Miliar)
    df['daily_value'] = df['Close'] * df['Volume']
    avg_value_20d = df['daily_value'].rolling(20).mean().iloc[-1]
    if avg_value_20d < MIN_AVG_VALUE:
        return False, {}

    close_now = df['Close'].iloc[-1]
    low_now = df['Low'].iloc[-1]
    volume_now = df['Volume'].iloc[-1]
    volume_avg20 = df['Volume'].rolling(20).mean().iloc[-1]

    # Ambil histori 20 candle sebelum 5 candle terakhir untuk menentukan Resistance Awal
    hist_highs = df['High'].iloc[-25:-5].values
    resistance_line = np.max(hist_highs)

    # 2. SYARAT FASE 1: PERNAH BREAKOUT DALAM 5 CANDLE TERAKHIR
    # Cek apakah dalam 2-5 hari terakhir harga pernah berhasil menembus Resistance ini
    recent_closes = df['Close'].iloc[-5:-1].values
    had_breakout = np.any(recent_closes > resistance_line)

    if not had_breakout:
        return False, {}

    # 3. SYARAT FASE 2 & 3: RETEST DENGAN VOLUME SEPI & REBOUND HARI INI
    # A. Harga saat ini/hari ini sedang berada di dekat area Resistance (Toleransi 0% - 3% di atas garis)
    is_testing_support = (low_now <= resistance_line * 1.03) and (close_now >= resistance_line)
    
    # B. Koreksi / Retest WAJIB ber-volume sepi (lebih rendah dari rata-rata 20 hari)
    is_volume_dry = volume_now <= (1.2 * volume_avg20)

    # C. Candle hari ini tidak boleh jebol ke bawah (Close > Resistance)
    is_holding_support = close_now >= resistance_line

    if is_testing_support and is_volume_dry and is_holding_support:
        value_now = close_now * volume_now
        # Hitung jarak harga sekarang dengan garis support baru (%)
        distance_to_support_pct = round(((close_now - resistance_line) / resistance_line) * 100, 1)

        info = {
            "price": int(close_now),
            "rbs_level": int(resistance_line),
            "value": value_now,
            "distance_pct": distance_to_support_pct
        }
        return True, info

    return False, {}

# =========================
# MAIN BOT (RUN SEKALI)
# =========================
def run_bot():
    symbols = load_symbols()

    send_telegram("🚀 *BOT RBS (RESISTANCE BECOME SUPPORT) SCANNER START*")
    print("Scanning market...")

    found = False

    for symbol in symbols:
        try:
            df = get_data(symbol)

            # Filter dasar nominal harga
            if len(df) < 30 or df['Close'].iloc[-1] < 100:
                continue

            is_valid, info = check_rbs_pattern(df)

            if is_valid:
                found = True
                clean_symbol = symbol.replace(".JK", "")

                message = f"""🛡️ *RBS (RETREAT & RETEST) SIGNAL*

*Stock* : #{clean_symbol}
*Price* : Rp {info['price']}
*TF*    : {INTERVAL}

*Level RBS (Atap -> Lantai)* : Rp {info['rbs_level']}
*Jarak dari Support* : +{info['distance_pct']}% (Sangat Dekat!)
*Kondisi* : RETEST SUPPORT DENGAN VOLUME SEPI

⚡ *Rencana Aksi Trading Plan:*
├─ *Area Buy*  : Rp {info['rbs_level']} - Rp {info['price']}
└─ *Stop Loss* : Rp {int(info['rbs_level'] * 0.97)} (Jebol 3% di bawah lantai)
"""
                send_telegram(message)
                print(f"🛡️ RBS PATTERN DETECTED: {clean_symbol}")

        except Exception as e:
            print("Error:", symbol, e)

    if not found:
        print("Tidak ada saham yang sedang retest RBS hari ini")
        send_telegram("❌ *Hasil Pemindaian:* Tidak ada saham valid yang sedang retest area RBS hari ini.")

    print("Proses scanning selesai.\n")

# =========================
# RUN
# =========================
if __name__ == "__main__":
    run_bot()