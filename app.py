import sqlite3
from datetime import date
import streamlit as st
import csv
import io
import pandas as pd  
# --- DB ---
conn = sqlite3.connect("nightlog.db", check_same_thread=False)
c = conn.cursor()

c.execute("""
CREATE TABLE IF NOT EXISTS nightlogs (
    log_date TEXT PRIMARY KEY,
    did TEXT,
    done TEXT,
    not_done TEXT,
    insight TEXT,
    steps INTEGER,
    sleep_hours REAL,
    sleep_quality TEXT,
    condition TEXT,
    mental TEXT,
    tomorrow TEXT,
    note TEXT
)
""")
conn.commit()


def fetch_dates():
    c.execute("SELECT log_date FROM nightlogs ORDER BY log_date DESC")
    return [row[0] for row in c.fetchall()]
from datetime import date, timedelta  # ← 既に date はあるけど、timedelta を使う

def has_today_log() -> bool:
    today = date.today().isoformat()
    c.execute(
        "SELECT 1 FROM nightlogs WHERE log_date = ? LIMIT 1",
        (today,)
    )
    return c.fetchone() is not None


def get_streak_days() -> int:
    """今日を基準に、連続でログがある日数を返す"""
    # DBにある日付一覧（新しい順）
    dates = fetch_dates()
    if not dates:
        return 0

    date_set = set(dates)  # 'YYYY-MM-DD' の集合

    streak = 0
    d = date.today()

    while d.isoformat() in date_set:
        streak += 1
        d = d - timedelta(days=1)

    return streak

def fetch_summary(days: int = 7):
    c.execute("""
        SELECT
            COUNT(*) as cnt,
            AVG(steps) as avg_steps,
            AVG(sleep_hours) as avg_sleep
        FROM nightlogs
        WHERE log_date >= date('now', ?)
    """, (f"-{days} days",))
    return c.fetchone()

def fetch_trend(limit: int = 60):
    c.execute("""
        SELECT log_date, steps, sleep_hours
        FROM nightlogs
        ORDER BY log_date ASC
        LIMIT ?
    """, (limit,))
    return c.fetchall()

def fetch_log(log_date: str):
    c.execute("""
        SELECT log_date, did, done, not_done, insight, steps, sleep_hours,
               sleep_quality, condition, mental, tomorrow, note
        FROM nightlogs
        WHERE log_date = ?
    """, (log_date,))
    return c.fetchone()

def fetch_all_logs():
    c.execute("""
        SELECT log_date, did, done, not_done, insight,
               steps, sleep_hours, sleep_quality,
               condition, mental, tomorrow, note
        FROM nightlogs
        ORDER BY log_date ASC
    """)
    return c.fetchall()

def fetch_logs(limit: int = 200):
    c.execute("""
        SELECT log_date, steps, sleep_hours, mental, condition
        FROM nightlogs
        ORDER BY log_date DESC
        LIMIT ?
    """, (limit,))
    return c.fetchall()

def show_text_block(title: str, value: str):
    st.subheader(title)
    if value and str(value).strip():
        st.write(value)
    else:
        st.info("今日はまだ書かれていません")

# --- UI ---
st.set_page_config(page_title="夜ログ", layout="centered")

st.title("夜ログ")
st.caption(f"日付：{date.today().isoformat()}")
streak = get_streak_days()

if streak >= 7:
    st.metric("連続記録", f"🏆 {streak}日")
elif streak >= 3:
    st.metric("連続記録", f"🔥 {streak}日")
elif streak >= 1:
    st.metric("連続記録", f"🙂 {streak}日")
else:
    st.metric("連続記録", "まだ記録なし")

if streak >= 30:
    st.success("🏅 30日継続！完全に習慣化してる")
elif streak >= 7:
    st.success("🎖️ 7日継続！いい流れ")

today_str = date.today().isoformat()
dates = fetch_dates()

if today_str not in dates:
    st.warning("⚠️ 今日はまだ夜ログを書いていません")
else:
    st.success("✅ 今日の夜ログは記録済みです")


tab_write, tab_history = st.tabs(["今日を書く", "過去ログ"])

with tab_write:
    with st.form("nightlog_form", clear_on_submit=True):
        did = st.text_area("今日やったこと", key="did")
        done = st.text_area("できたこと", key="done")
        not_done = st.text_area("できなかったこと", key="not_done")
        insight = st.text_area("今日の気づき", key="insight")

        steps = st.number_input("歩数", min_value=0, key="steps")
        sleep_hours = st.number_input("睡眠時間（時間）", min_value=0.0, key="sleep_hours")

        sleep_quality = st.selectbox("睡眠の質", ["良い", "普通", "悪い"], key="sleep_quality")
        condition = st.selectbox("体調", ["良い", "普通", "悪い"], key="condition")
        mental = st.selectbox("メンタル", ["安定", "普通", "しんどい"], key="mental")

        tomorrow = st.text_input("明日やること（1つだけ）", key="tomorrow")
        note = st.text_area("一言", key="note")

        submitted = st.form_submit_button("保存")

    if submitted:
        today = date.today().isoformat()
        c.execute("""
            INSERT OR REPLACE INTO nightlogs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            today, did, done, not_done, insight,
            int(steps), float(sleep_hours), sleep_quality,
            condition, mental, tomorrow, note
        ))
        conn.commit()
        st.success("保存しました！")
        st.rerun()


with tab_history:
    st.subheader("サマリー")

    col1, col2 = st.columns(2)
    with col1:
        w = fetch_summary(7)
        st.caption("直近7日")
        st.metric("記録日数", f"{w[0]}日")
        st.metric("平均睡眠", f"{(w[2] or 0):.1f}h")
        st.metric("平均歩数", f"{int(w[1] or 0)}歩")

    with col2:
        m = fetch_summary(30)
        st.caption("直近30日")
        st.metric("記録日数", f"{m[0]}日")
        st.metric("平均睡眠", f"{(m[2] or 0):.1f}h")
        st.metric("平均歩数", f"{int(m[1] or 0)}歩")


        st.subheader("過去ログ一覧")

        rows = fetch_logs(limit=365)

        months = ["すべて"] + sorted({r[0][:7] for r in rows}, reverse=True)
        selected_month = st.selectbox("月で絞る", months)

        if selected_month == "すべて":
            filtered = rows
        else:
            filtered = [r for r in rows if r[0].startswith(selected_month)]
            st.caption(f"表示中：{len(filtered)}件 / 全体：{len(rows)}件")

        st.caption(f"表示中：{len(filtered)}件 / 全体：{len(rows)}件")
    import pandas as pd  # ファイル上部のimportに追加

    st.subheader("推移（直近）")
    trend = fetch_trend(60)
    if trend:
        df = pd.DataFrame(trend, columns=["date", "steps", "sleep_hours"])
        df["date"] = pd.to_datetime(df["date"])

        st.line_chart(df.set_index("date")[["steps"]])
        st.line_chart(df.set_index("date")[["sleep_hours"]])
    else:
        st.info("まだグラフに出せるログがありません。")

        # --- CSVエクスポート（一覧） ---
fname = "nightlog_all.csv" if selected_month == "すべて" else f"nightlog_{selected_month}.csv"
if filtered:
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)
    writer.writerow(["日付", "歩数", "睡眠(h)", "メンタル", "体調"])
    for r in filtered:
        writer.writerow([r[0], r[1], r[2], r[3], r[4]])


    st.caption("CSV（一覧）：今表示している一覧だけ / CSV（全文）：全ログ")
    st.download_button(
        "CSV（一覧）",
        data=csv_buffer.getvalue().encode("utf-8-sig"),
        file_name=fname,
        mime="text/csv",
    )
else:
    st.caption("この条件ではログがありません。")

# --- CSVエクスポート（全文） ---
all_logs = fetch_all_logs()
if all_logs:
    csv_full = io.StringIO()
    writer_full = csv.writer(csv_full)
    writer_full.writerow([
        "日付","今日やったこと","できたこと","できなかったこと","今日の気づき",
        "歩数","睡眠時間","睡眠の質","体調","メンタル","明日やること","一言"
    ])
    for r in all_logs:
        writer_full.writerow(r)

    st.download_button(
        "CSV（全文）",
        data=csv_full.getvalue().encode("utf-8-sig"),
        file_name="nightlog_full.csv",
        mime="text/csv",
    )


else:
    st.caption("この条件ではログがありません。")

    # --- 一覧表示 ---
    table = [
        {
            "日付": r[0],
            "歩数": r[1] if r[1] is not None else 0,
            "睡眠": r[2] if r[2] is not None else 0.0,
            "メンタル": r[3] or "",
            "体調": r[4] or "",
        }
        for r in filtered
    ]
    st.dataframe(table, use_container_width=True)

    st.divider()

    # --- 日付選択 → 詳細 ---
    dates = fetch_dates()
    if not dates:
        st.info("まだログがありません。先に「今日を書く」で保存してね。")
    else:
        selected = st.selectbox("日付を選んで詳細を見る", dates)
        record = fetch_log(selected)

        if record is None:
            st.error("その日のログが見つかりませんでした。")
        else:
            (d, did, done, not_done, insight, steps, sleep_hours,
             sleep_quality, condition, mental, tomorrow, note) = record

            st.markdown(f"## 詳細：{d}")

            show_text_block("今日やったこと", did)
            show_text_block("できたこと", done)
            show_text_block("できなかったこと", not_done)
            show_text_block("今日の気づき", insight)

            st.subheader("数値・状態")
            st.write(f"歩数：{steps}")
            st.write(f"睡眠：{sleep_hours}時間（質：{sleep_quality}）")
            st.write(f"体調：{condition}")
            st.write(f"メンタル：{mental}")

            show_text_block("明日やること（1つだけ）", tomorrow)
            show_text_block("一言", note)
