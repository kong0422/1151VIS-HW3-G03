import csv
import datetime
import os
import random
import re
import time
import urllib.parse
from typing import Dict, List, Optional, Set, Tuple
from playwright.sync_api import sync_playwright

INPUT_CSV = "papers-template.csv"
OUTPUT_CSV = "papers-output.csv"

TARGET_SITE = {
    "name": "風傳媒",
    "site": "storm.mg",
}
TARGET_YEAR = 2026
TARGET_MONTHS = set(range(1, 12))  # 1 ~ 11 月


def parse_publish_date(
    datetime_attr: str, card_text: str, now: datetime.datetime
) -> Optional[datetime.date]:
    """從卡片的 <time datetime> 或文字中解析發布日期"""
    # 1. 優先解析標準 ISO 格式 (例如 2026-05-12T10:30:00+08:00)
    for source in (datetime_attr or "", card_text or ""):
        m = re.search(r"(20\d{2})[-/\.年](\d{1,2})[-/\.月](\d{1,2})", source)
        if m:
            try:
                return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass

    # 2. 處理近期新聞可能顯示的相對時間 (例如「3小時前」、「2天前」)
    text = card_text or ""
    if "剛剛" in text or "分鐘前" in text or "小時前" in text:
        return now.date()
    if "昨天" in text:
        return (now - datetime.timedelta(days=1)).date()
    m_days = re.search(r"(\d+)\s*天前", text)
    if m_days:
        return (now - datetime.timedelta(days=int(m_days.group(1)))).date()

    return None


def fetch_date_from_article_meta(context, article_url: str) -> Optional[datetime.date]:
    """若搜尋列表卡片未顯示日期，透過內頁 meta 標籤補抓發布日期"""
    try:
        resp = context.request.get(article_url, timeout=15000)
        if not resp.ok:
            return None
        html = resp.text()
        m = re.search(
            r'(?:article:published_time|datePublished|pubdate)["\']?\s*[:=]\s*["\'](20\d{2}-\d{2}-\d{2})',
            html,
            re.IGNORECASE,
        )
        if m:
            parts = m.group(1).split("-")
            return datetime.date(int(parts[0]), int(parts[1]), int(parts[2]))
    except Exception:
        pass
    return None


def extract_storm_cards(page) -> List[Dict[str, str]]:
    """從風傳媒搜尋結果頁擷取每篇新聞的 URL、標題與日期資訊"""
    return page.evaluate("""() => {
        const anchors = Array.from(document.querySelectorAll('a[href]'));
        const seenIds = new Set();
        const items = [];

        for (const a of anchors) {
            const rawHref = a.getAttribute('href') || '';
            // 風傳媒文章網址格式主要為 /article/數字 或 /localarticle/數字
            const match = rawHref.match(/\\/(?:local)?article\\/(\\d+)/);
            if (!match) continue;

            const articleId = match[1];
            if (seenIds.has(articleId)) continue;

            // 向上尋找單篇新聞卡片容器（不包含其他不同文章 ID 的最小父層）
            let card = a;
            for (let i = 0; i < 5; i++) {
                if (!card.parentElement) break;
                const parent = card.parentElement;
                const parentArticleIds = new Set(
                    Array.from(parent.querySelectorAll('a[href]'))
                        .map(el => (el.getAttribute('href') || '').match(/\\/(?:local)?article\\/(\\d+)/))
                        .filter(Boolean)
                        .map(m => m[1])
                );
                if (parentArticleIds.size > 1) break;
                card = parent;
            }

            const timeEl = card.querySelector('time');
            const datetimeAttr = timeEl ? (timeEl.getAttribute('datetime') || '') : '';
            const cardText = (card.innerText || '').trim();
            const titleText = (a.innerText || '').trim() || cardText.split('\\n')[0];

            if (!titleText) continue;
            seenIds.add(articleId);

            const fullUrl = rawHref.startsWith('http')
                ? rawHref.split('#')[0]
                : ('https://www.storm.mg' + (rawHref.startsWith('/') ? '' : '/') + rawHref.split('#')[0]);

            items.push({
                id: articleId,
                url: fullUrl,
                title: titleText,
                datetimeAttr: datetimeAttr,
                cardText: cardText
            });
        }
        return items;
    }""")


def go_to_next_page(page, keyword: str, next_page_num: int) -> bool:
    """嘗試點擊下一頁按鈕；若無按鈕則直接以 ?q=...&page=N 換頁"""
    next_selectors = [
        "a[rel='next']",
        "a:has-text('下一頁')",
        "button:has-text('下一頁')",
        f".pagination a:has-text('{next_page_num}')",
        f"nav a:has-text('{next_page_num}')",
    ]
    for sel in next_selectors:
        loc = page.locator(sel)
        if loc.count() > 0:
            try:
                loc.first.click(timeout=8000)
                page.wait_for_load_state("domcontentloaded", timeout=15000)
                time.sleep(random.uniform(2.0, 3.0))
                return True
            except Exception:
                continue

    # 備援：直接透過網址參數換頁
    encoded_kw = urllib.parse.quote(keyword)
    # next_url = f"https://www.storm.mg/site-search/result?q={encoded_kw}&page={next_page_num}"
    next_url = f"https://www.storm.mg/search/{encoded_kw}?page={next_page_num}"
    try:
        page.goto(next_url, wait_until="domcontentloaded", timeout=20000)
        time.sleep(random.uniform(2.0, 3.0))
        return True
    except Exception:
        return False


def crawl_keyword_counts(page, context, keyword: str) -> Dict[int, int]:
    """針對單一關鍵字爬取風傳媒站內搜尋，回傳 {月份(1~11): 筆數}"""
    month_counts: Dict[int, int] = {m: 0 for m in TARGET_MONTHS}
    seen_article_ids: Set[str] = set()
    now = datetime.datetime.now()

    encoded_kw = urllib.parse.quote(keyword)
    start_url = f"https://www.storm.mg/search/{encoded_kw}"

    print(f"\n🔍 開始搜尋【{TARGET_SITE['name']}】關鍵字：「{keyword}」")
    page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
    time.sleep(random.uniform(2.0, 3.5))

    page_num = 1
    older_than_2026_streak = 0  # 連續出現早於 2026-01-01 的文章數

    while page_num <= 60:
        # 捲動確保懶載入卡片完整顯示
        for _ in range(3):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(0.6)

        cards = extract_storm_cards(page)
        if not cards:
            if page_num == 1:
                print(f"   ⚠️ 第 1 頁未偵測到任何文章卡片（目前網址：{page.url}）")
            break

        # 第 1 頁印出一筆抽樣，方便確認標題與日期解析是否正確
        if page_num == 1:
            sample = cards[0]
            sample_date = parse_publish_date(sample["datetimeAttr"], sample["cardText"], now)
            print(f"   📌 第 1 頁共 {len(cards)} 筆，首筆抽樣：{sample_date} | {sample['title'][:28]}...")

        new_items_in_page = 0
        for item in cards:
            aid = item["id"]
            if aid in seen_article_ids:
                continue
            seen_article_ids.add(aid)
            new_items_in_page += 1

            pub_date = parse_publish_date(item["datetimeAttr"], item["cardText"], now)
            if pub_date is None:
                pub_date = fetch_date_from_article_meta(context, item["url"])

            if pub_date is None:
                continue

            if pub_date.year == TARGET_YEAR and pub_date.month in TARGET_MONTHS:
                month_counts[pub_date.month] += 1
                older_than_2026_streak = 0
            elif pub_date < datetime.date(TARGET_YEAR, 1, 1):
                older_than_2026_streak += 1
            else:
                # 2026 年 12 月的文章，略過不計並繼續往舊文章翻頁
                older_than_2026_streak = 0

        # 若本頁沒有任何新文章（已達末頁），或連續 6 篇早於 2026-01-01，停止翻頁
        if new_items_in_page == 0 or older_than_2026_streak >= 6:
            break

        page_num += 1
        if not go_to_next_page(page, keyword, page_num):
            break

    summary = ", ".join(f"{m}月:{month_counts[m]}" for m in range(1, 12))
    print(f"   ✅ 「{keyword}」統計完成 -> {summary}")
    return month_counts


def save_rows(filepath: str, fieldnames: List[str], rows: List[dict]):
    with open(filepath, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    source_file = OUTPUT_CSV if os.path.exists(OUTPUT_CSV) else INPUT_CSV
    with open(source_file, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    # 找出 CSV 中屬於「風傳媒」的所有不重複關鍵字（依原始順序）
    storm_keywords: List[str] = []
    for r in rows:
        if r.get("paper") == TARGET_SITE["name"]:
            kw = r.get("keyword", "").strip()
            if kw and kw not in storm_keywords:
                storm_keywords.append(kw)

    print(f"已載入 {source_file}，【{TARGET_SITE['name']}】共有 {len(storm_keywords)} 個關鍵字：{storm_keywords}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            locale="zh-TW",
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        for kw in storm_keywords:
            month_counts = crawl_keyword_counts(page, context, kw)

            # 將該關鍵字 1~11 月的結果寫入對應列
            for r in rows:
                if r.get("paper") == TARGET_SITE["name"] and r.get("keyword", "").strip() == kw:
                    m_str = r.get("month", "").strip()
                    if m_str.isdigit() and int(m_str) in month_counts:
                        r["count"] = str(month_counts[int(m_str)])

            # 每完成一個關鍵字就立即存檔
            save_rows(OUTPUT_CSV, fieldnames, rows)
            time.sleep(random.uniform(2.0, 4.0))

        browser.close()

    print(f"\n🎉 【{TARGET_SITE['name']}】全部完成，已儲存至 {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
