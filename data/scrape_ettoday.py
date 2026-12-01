import csv
import datetime
import os
import random
import re
import time
import urllib.parse
from typing import Dict, List, Optional, Set
from playwright.sync_api import sync_playwright

INPUT_CSV = "papers-template.csv"
OUTPUT_CSV = "papers-output.csv"

TARGET_SITE = {
    "name": "ETtoday",
    "site": "ettoday.net",
}
TARGET_YEAR = 2026
TARGET_MONTHS = set(range(1, 12))  # 1 ~ 11 月


def parse_ettoday_date(
    url: str, date_text: str, card_text: str, now: datetime.datetime
) -> Optional[datetime.date]:
    """依序從網址 (/news/YYYYMMDD/...)、日期標籤與卡片文字解析發布日期"""
    # 1. ETtoday 新聞網址通常直接包含 8 碼日期，例如 /news/20260512/2912345.htm
    m_url = re.search(r"/news/(20\d{2})(\d{2})(\d{2})/", url or "")
    if m_url:
        try:
            return datetime.date(int(m_url.group(1)), int(m_url.group(2)), int(m_url.group(3)))
        except ValueError:
            pass

    # 2. 解析卡片內的日期字串，例如 (2026-05-12 14:30) 或 2026/05/12
    for source in (date_text or "", card_text or ""):
        m = re.search(r"(20\d{2})[-/\.年](\d{1,2})[-/\.月](\d{1,2})", source)
        if m:
            try:
                return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass

    # 3. 處理相對時間
    text = f"{date_text} {card_text}"
    if "剛剛" in text or "分鐘前" in text or "小時前" in text:
        return now.date()
    if "昨天" in text:
        return (now - datetime.timedelta(days=1)).date()
    m_days = re.search(r"(\d+)\s*天前", text)
    if m_days:
        return (now - datetime.timedelta(days=int(m_days.group(1)))).date()

    return None


def fetch_date_from_article_meta(context, article_url: str) -> Optional[datetime.date]:
    """若列表與網址皆無日期，從內頁 meta 標籤補抓發布日期"""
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


def extract_ettoday_cards(page) -> List[Dict[str, str]]:
    """從 ETtoday 站內搜尋結果主區塊擷取新聞卡片（排除右側熱門/最新側邊欄）"""
    return page.evaluate("""() => {
        // 限定在主內容區 (.c1 或 .result_archive)，排除側邊欄 (.c2, .c3, aside)
        const mainContainer =
            document.querySelector('.c1 .result_archive') ||
            document.querySelector('.result_archive') ||
            document.querySelector('.c1') ||
            document.body;

        const boxes = Array.from(mainContainer.querySelectorAll('.box_2'));
        const seenIds = new Set();
        const items = [];

        // 優先從標準搜尋結果卡片 (.box_2) 擷取
        if (boxes.length > 0) {
            for (const box of boxes) {
                if (box.closest('.c2, .c3, aside, [class*="sidebar"], [class*="hot"]')) continue;

                const linkEl = box.querySelector('h2 a[href], .pic a[href], a[href*="/news/"]');
                if (!linkEl) continue;

                const rawHref = (linkEl.getAttribute('href') || '').trim();
                if (!rawHref || !rawHref.includes('ettoday.net') && !rawHref.startsWith('/')) continue;

                const idMatch = rawHref.match(/\\/(\\d+)\\.htm/);
                const articleId = idMatch ? idMatch[1] : rawHref.split('#')[0];
                if (seenIds.has(articleId)) continue;
                seenIds.add(articleId);

                const titleEl = box.querySelector('h2 a') || linkEl;
                const dateEl = box.querySelector('span.date, .date, time');
                const fullUrl = rawHref.startsWith('http')
                    ? rawHref.split('#')[0]
                    : ('https://www.ettoday.net' + (rawHref.startsWith('/') ? '' : '/') + rawHref.split('#')[0]);

                items.push({
                    id: articleId,
                    url: fullUrl,
                    title: (titleEl.innerText || '').trim(),
                    dateText: dateEl ? (dateEl.innerText || '').trim() : '',
                    cardText: (box.innerText || '').trim()
                });
            }
            return items;
        }

        // 備援：若版面結構不同，直接從主容器內篩選新聞連結
        const anchors = Array.from(mainContainer.querySelectorAll('a[href*="/news/"]'));
        for (const a of anchors) {
            if (a.closest('.c2, .c3, aside, [class*="sidebar"], [class*="hot"]')) continue;
            const rawHref = (a.getAttribute('href') || '').trim();
            const idMatch = rawHref.match(/\\/(\\d+)\\.htm/);
            if (!idMatch) continue;

            const articleId = idMatch[1];
            if (seenIds.has(articleId)) continue;

            const title = (a.innerText || '').trim();
            if (!title) continue;
            seenIds.add(articleId);

            const card = a.closest('div, li, article') || a.parentElement;
            const dateEl = card ? card.querySelector('span.date, .date, time') : null;
            const fullUrl = rawHref.startsWith('http')
                ? rawHref.split('#')[0]
                : ('https://www.ettoday.net' + (rawHref.startsWith('/') ? '' : '/') + rawHref.split('#')[0]);

            items.push({
                id: articleId,
                url: fullUrl,
                title: title,
                dateText: dateEl ? (dateEl.innerText || '').trim() : '',
                cardText: card ? (card.innerText || '').trim() : title
            });
        }
        return items;
    }""")


def go_to_next_page(page, keyword: str, next_page_num: int) -> bool:
    """點擊下一頁按鈕，或直接透過 doSearch.php?keywords=...&idx=1&page=N 換頁"""
    next_selectors = [
        ".menu_page a:has-text('下一頁')",
        "a:has-text('下一頁')",
        f".menu_page a:has-text('{next_page_num}')",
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

    encoded_kw = urllib.parse.quote(keyword)
    # https://www.ettoday.net/news_search/doSearch.php?keywords=%E6%95%AC%E8%80%81%E5%8D%A1
    next_url = f"https://www.ettoday.net/news_search/doSearch.php?keywords={encoded_kw}&idx=1&page={next_page_num}"
    try:
        page.goto(next_url, wait_until="domcontentloaded", timeout=20000)
        time.sleep(random.uniform(2.0, 3.0))
        return True
    except Exception:
        return False


def crawl_keyword_counts(page, context, keyword: str) -> Dict[int, int]:
    """針對單一關鍵字爬取 ETtoday 站內搜尋，回傳 {月份(1~11): 筆數}"""
    month_counts: Dict[int, int] = {m: 0 for m in TARGET_MONTHS}
    seen_article_ids: Set[str] = set()
    now = datetime.datetime.now()

    encoded_kw = urllib.parse.quote(keyword)
    start_url = f"https://www.ettoday.net/news_search/doSearch.php?keywords={encoded_kw}&idx=1"

    print(f"\n🔍 開始搜尋【{TARGET_SITE['name']}】關鍵字：「{keyword}」")
    page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
    time.sleep(random.uniform(2.0, 3.5))

    page_num = 1
    older_than_2026_streak = 0  # 連續出現早於 2026-01-01 的文章數

    while page_num <= 80:
        for _ in range(2):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(0.5)

        cards = extract_ettoday_cards(page)
        if not cards:
            if page_num == 1:
                print(f"   ⚠️ 第 1 頁未偵測到任何文章卡片（目前網址：{page.url}）")
            break

        if page_num == 1:
            sample = cards[0]
            sample_date = parse_ettoday_date(sample["url"], sample["dateText"], sample["cardText"], now)
            print(f"   📌 第 1 頁共 {len(cards)} 筆，首筆抽樣：{sample_date} | {sample['title'][:28]}...")

        new_items_in_page = 0
        for item in cards:
            aid = item["id"]
            if aid in seen_article_ids:
                continue
            seen_article_ids.add(aid)
            new_items_in_page += 1

            pub_date = parse_ettoday_date(item["url"], item["dateText"], item["cardText"], now)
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
                # 2026 年 12 月之後的文章，略過不計並繼續往舊文章翻頁
                older_than_2026_streak = 0

        # 若本頁無新文章（已達末頁），或連續 8 篇早於 2026-01-01，停止翻頁
        if new_items_in_page == 0 or older_than_2026_streak >= 8:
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


def launch_browser(playwright):
    """優先使用本機 Google Chrome，若無則改用預設 Chromium"""
    try:
        return playwright.chromium.launch(channel="chrome", headless=False)
    except Exception:
        return playwright.chromium.launch(headless=False)


def main():
    source_file = OUTPUT_CSV if os.path.exists(OUTPUT_CSV) else INPUT_CSV
    with open(source_file, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    target_keywords: List[str] = []
    for r in rows:
        if r.get("paper") == TARGET_SITE["name"]:
            kw = r.get("keyword", "").strip()
            if kw and kw not in target_keywords:
                target_keywords.append(kw)

    print(f"已載入 {source_file}，【{TARGET_SITE['name']}】共有 {len(target_keywords)} 個關鍵字：{target_keywords}")

    with sync_playwright() as p:
        browser = launch_browser(p)
        context = browser.new_context(
            locale="zh-TW",
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        for kw in target_keywords:
            month_counts = crawl_keyword_counts(page, context, kw)

            for r in rows:
                if r.get("paper") == TARGET_SITE["name"] and r.get("keyword", "").strip() == kw:
                    m_str = r.get("month", "").strip()
                    if m_str.isdigit() and int(m_str) in month_counts:
                        r["count"] = str(month_counts[int(m_str)])

            save_rows(OUTPUT_CSV, fieldnames, rows)
            time.sleep(random.uniform(2.0, 4.0))

        browser.close()

    print(f"\n🎉 【{TARGET_SITE['name']}】全部完成，已儲存至 {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
