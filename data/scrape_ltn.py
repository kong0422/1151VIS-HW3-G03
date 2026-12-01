import csv
import datetime
import os
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from typing import Dict, List, Optional, Set
from playwright.sync_api import sync_playwright

INPUT_CSV = "papers-template.csv"
OUTPUT_CSV = "papers-output.csv"
PROFILE_DIR = "./chrome_profile"
DEBUG_PORT = 9222

SKIP_COMPLETED_KEYWORDS = True   # True：自動跳過 papers-output.csv 中已全部填完的關鍵字
PRESERVE_EXISTING_CELLS = True   # True：保留範本中原本已有數字的儲存格（如婚育宅 1~4 月）

TARGET_SITE = {
    "name": "自由時報",
    "site": "ltn.com.tw",
}
TARGET_YEAR = 2026
TARGET_MONTHS = set(range(1, 12))  # 1 ~ 11 月


def parse_ltn_date(
    time_text: str, datetime_attr: str, card_text: str, now: datetime.datetime
) -> Optional[datetime.date]:
    """從自由時報搜尋結果卡片的 span.time 或文字解析發布日期"""
    # 1. 優先解析標準日期格式（例如 2026/05/12 14:30 或 2026-05-12）
    for source in (time_text or "", datetime_attr or "", card_text or ""):
        m = re.search(r"(20\d{2})[-/\.年](\d{1,2})[-/\.月](\d{1,2})", source)
        if m:
            try:
                return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass

    # 2. 處理近期新聞可能顯示的相對時間（例如「3小時前」、「2天前」）
    text = f"{time_text} {card_text}"
    if "剛剛" in text or "分鐘前" in text or "小時前" in text:
        return now.date()
    if "昨天" in text:
        return (now - datetime.timedelta(days=1)).date()
    m_days = re.search(r"(\d+)\s*天前", text)
    if m_days:
        return (now - datetime.timedelta(days=int(m_days.group(1)))).date()

    return None


def fetch_date_from_article_meta(context, article_url: str) -> Optional[datetime.date]:
    """若列表卡片未顯示日期，透過內頁 meta 標籤補抓發布日期"""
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


def extract_ltn_cards(page) -> List[Dict[str, str]]:
    """從自由時報站內搜尋主區塊擷取新聞卡片（排除側邊欄與熱門推薦）"""
    return page.evaluate("""() => {
        const mainContainer =
            document.querySelector('.search_list') ||
            document.querySelector('.whitecon') ||
            document.querySelector('section') ||
            document.body;

        const listItems = Array.from(mainContainer.querySelectorAll('ul.list > li'));
        const seenIds = new Set();
        const items = [];

        function normalizeUrl(rawHref) {
            if (!rawHref) return '';
            const clean = rawHref.split('#')[0].split('?')[0].trim();
            if (clean.startsWith('http')) return clean;
            return 'https://news.ltn.com.tw' + (clean.startsWith('/') ? '' : '/') + clean;
        }

        function isLtnUrl(fullUrl) {
            try {
                const host = new URL(fullUrl).hostname.toLowerCase();
                return host === 'ltn.com.tw' || host.endsWith('.ltn.com.tw');
            } catch (e) {
                return false;
            }
        }

        function extractArticleId(fullUrl) {
            const m = fullUrl.match(/\\/(?:breakingnews|paper)\\/(\\d+)/);
            return m ? m[1] : fullUrl;
        }

        // 1. 優先從標準搜尋結果列表 (ul.list > li) 擷取
        if (listItems.length > 0) {
            for (const li of listItems) {
                if (li.closest('aside, .sidebar, .right_side, [class*="hot"], [class*="popular"], [class*="rank"]')) continue;

                const linkEl = li.querySelector('a.tit[href], h3 a[href], .cont a[href], a[href]');
                if (!linkEl) continue;

                const fullUrl = normalizeUrl(linkEl.getAttribute('href'));
                if (!isLtnUrl(fullUrl) || fullUrl.includes('search.ltn.com.tw')) continue;

                const articleId = extractArticleId(fullUrl);
                if (seenIds.has(articleId)) continue;

                const title = (linkEl.innerText || '').trim();
                if (!title) continue;
                seenIds.add(articleId);

                const timeEl = li.querySelector('span.time, .time, time');
                items.push({
                    id: articleId,
                    url: fullUrl,
                    title: title,
                    datetimeAttr: timeEl ? (timeEl.getAttribute('datetime') || '') : '',
                    timeText: timeEl ? (timeEl.innerText || '').trim() : '',
                    cardText: (li.innerText || '').trim()
                });
            }
            if (items.length > 0) return items;
        }

        // 2. 備援：從主內容區擷取新聞連結
        const anchors = Array.from(mainContainer.querySelectorAll('a[href]'));
        for (const a of anchors) {
            if (a.closest('aside, .sidebar, .right_side, [class*="hot"], [class*="popular"], [class*="rank"]')) continue;

            const fullUrl = normalizeUrl(a.getAttribute('href'));
            if (!isLtnUrl(fullUrl) || fullUrl.includes('search.ltn.com.tw')) continue;
            if (!/\\/(?:breakingnews|paper|article)\\//.test(fullUrl)) continue;

            const articleId = extractArticleId(fullUrl);
            if (seenIds.has(articleId)) continue;

            const title = (a.innerText || '').trim();
            if (!title || title.length < 4) continue;
            seenIds.add(articleId);

            const card = a.closest('li, article, div') || a.parentElement;
            const timeEl = card ? card.querySelector('span.time, .time, time') : null;
            items.push({
                id: articleId,
                url: fullUrl,
                title: title,
                datetimeAttr: timeEl ? (timeEl.getAttribute('datetime') || '') : '',
                timeText: timeEl ? (timeEl.innerText || '').trim() : '',
                cardText: card ? (card.innerText || '').trim() : title
            });
        }
        return items;
    }""")


def go_to_next_page(page, keyword: str, next_page_num: int) -> bool:
    """點擊下一頁按鈕，或直接透過 search.ltn.com.tw/list?keyword=...&page=N 換頁"""
    next_selectors = [
        ".pagination a.p_next",
        ".pagination a:has-text('下一頁')",
        "a[rel='next']",
        f".pagination a:has-text('{next_page_num}')",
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
    next_url = f"https://search.ltn.com.tw/list?keyword={encoded_kw}&page={next_page_num}"
    try:
        page.goto(next_url, wait_until="domcontentloaded", timeout=20000)
        time.sleep(random.uniform(2.0, 3.0))
        return True
    except Exception:
        return False


def crawl_keyword_counts(page, context, keyword: str) -> Dict[int, int]:
    """針對單一關鍵字爬取自由時報站內搜尋，回傳 {月份(1~11): 筆數}"""
    month_counts: Dict[int, int] = {m: 0 for m in TARGET_MONTHS}
    seen_article_ids: Set[str] = set()
    now = datetime.datetime.now()

    encoded_kw = urllib.parse.quote(keyword)
    start_url = f"https://search.ltn.com.tw/list?keyword={encoded_kw}"

    print(f"\n🔍 開始搜尋【{TARGET_SITE['name']}】關鍵字：「{keyword}」")
    page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
    try:
        page.wait_for_selector("ul.list > li, .search_list, .no_data", timeout=10000)
    except Exception:
        pass
    time.sleep(random.uniform(2.0, 3.5))

    page_num = 1
    older_than_2026_streak = 0

    while page_num <= 80:
        for _ in range(2):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(0.5)

        cards = extract_ltn_cards(page)
        if not cards:
            if page_num == 1:
                print(f"   ⚠️ 第 1 頁未偵測到任何文章卡片（目前網址：{page.url}）")
            break

        if page_num == 1:
            sample = cards[0]
            sample_date = parse_ltn_date(
                sample["timeText"], sample["datetimeAttr"], sample["cardText"], now
            )
            print(f"   📌 第 1 頁共 {len(cards)} 筆，首筆抽樣：{sample_date} | {sample['title'][:28]}...")

        new_items_in_page = 0
        for item in cards:
            aid = item["id"]
            if aid in seen_article_ids:
                continue
            seen_article_ids.add(aid)
            new_items_in_page += 1

            pub_date = parse_ltn_date(
                item["timeText"], item["datetimeAttr"], item["cardText"], now
            )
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


def find_chrome_executable() -> Optional[str]:
    if sys.platform.startswith("win"):
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        for path in candidates:
            if os.path.exists(path):
                return path
    elif sys.platform == "darwin":
        mac_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        if os.path.exists(mac_path):
            return mac_path
    return shutil.which("google-chrome") or shutil.which("chrome")


def connect_or_launch_chrome(playwright):
    """以原生方式啟動 Chrome 並透過 CDP 連線"""
    cdp_url = f"http://127.0.0.1:{DEBUG_PORT}"
    try:
        browser = playwright.chromium.connect_over_cdp(cdp_url)
        print("✅ 已連線至開啟中的 Chrome 視窗")
        return browser, browser.contexts[0]
    except Exception:
        pass

    chrome_path = find_chrome_executable()
    if chrome_path:
        abs_profile = os.path.abspath(PROFILE_DIR)
        os.makedirs(abs_profile, exist_ok=True)
        subprocess.Popen([
            chrome_path,
            f"--remote-debugging-port={DEBUG_PORT}",
            f"--user-data-dir={abs_profile}",
            "--no-first-run",
            "--no-default-browser-check",
        ])
        for _ in range(10):
            time.sleep(1)
            try:
                browser = playwright.chromium.connect_over_cdp(cdp_url)
                print("✅ 已啟動原生 Chrome 並建立連線")
                return browser, browser.contexts[0]
            except Exception:
                continue

    print("⚠️ 找不到原生 Chrome，改用預設方式啟動")
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=PROFILE_DIR,
        channel="chrome",
        headless=False,
        locale="zh-TW",
    )
    return None, context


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
        browser, context = connect_or_launch_chrome(p)
        page = context.pages[0] if context.pages else context.new_page()
        page.bring_to_front()

        for kw in target_keywords:
            kw_rows = [
                r for r in rows
                if r.get("paper") == TARGET_SITE["name"] and r.get("keyword", "").strip() == kw
            ]
            if SKIP_COMPLETED_KEYWORDS and kw_rows and all(r.get("count", "").strip() != "" for r in kw_rows):
                print(f"⏭️ 關鍵字「{kw}」已有完整資料，自動跳過")
                continue

            month_counts = crawl_keyword_counts(page, context, kw)

            for r in kw_rows:
                if PRESERVE_EXISTING_CELLS and r.get("count", "").strip() != "":
                    continue
                m_str = r.get("month", "").strip()
                if m_str.isdigit() and int(m_str) in month_counts:
                    r["count"] = str(month_counts[int(m_str)])

            save_rows(OUTPUT_CSV, fieldnames, rows)
            time.sleep(random.uniform(2.5, 4.5))

        if browser:
            browser.close()
        else:
            context.close()

    print(f"\n🎉 【{TARGET_SITE['name']}】全部完成，已儲存至 {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
