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
SKIP_COMPLETED_KEYWORDS = True  # True：自動跳過 papers-output.csv 中已抓完的關鍵字

TARGET_SITE = {
    "name": "中國時報",
    "site": "chinatimes.com",
}
TARGET_YEAR = 2026
TARGET_MONTHS = set(range(1, 12))  # 1 ~ 11 月


def is_cloudflare_challenge(page) -> bool:
    """偵測目前是否停留在 Cloudflare 執行安全驗證畫面"""
    try:
        title = page.title() or ""
        if any(k in title for k in ("執行安全驗證", "請稍候", "Just a moment", "Attention Required")):
            return True
        if page.locator("#challenge-running, #challenge-stage, iframe[src*='challenges.cloudflare.com']").count() > 0:
            return True
        body_text = page.inner_text("body", timeout=2000)
        if "執行安全驗證" in body_text or "Verifying you are human" in body_text:
            return True
    except Exception:
        # 頁面正在重新導向跳轉中
        return True
    return False


def wait_if_cloudflare(page):
    """若觸發 Cloudflare 安全驗證，暫停並等待驗證通過後自動繼續"""
    if not is_cloudflare_challenge(page):
        return

    print("   🛡️ 偵測到 Cloudflare 安全驗證，等待自動通過（若出現勾選框請手動點擊）...")
    waited = 0.0
    while is_cloudflare_challenge(page):
        time.sleep(1.5)
        waited += 1.5
        if waited % 15 == 0:
            print("   ⏳ 仍在等待安全驗證完成...")

    time.sleep(2.0)
    print("   ✅ 安全驗證已通過，繼續抓取！")


def parse_chinatimes_date(
    url: str, datetime_attr: str, time_text: str, card_text: str, now: datetime.datetime
) -> Optional[datetime.date]:
    """依序從 <time> 標籤、網址時間戳記 (/20260512...) 與卡片文字解析發布日期"""
    for source in (datetime_attr or "", time_text or "", card_text or ""):
        m = re.search(r"(20\d{2})[-/\.年](\d{1,2})[-/\.月](\d{1,2})", source)
        if m:
            try:
                return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass

    m_url = re.search(r"/(20\d{2})(\d{2})(\d{2})\d{6}-\d+", url or "")
    if m_url:
        try:
            return datetime.date(int(m_url.group(1)), int(m_url.group(2)), int(m_url.group(3)))
        except ValueError:
            pass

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


def extract_chinatimes_cards(page) -> List[Dict[str, str]]:
    """從中國時報站內搜尋結果主區塊擷取新聞卡片（排除側邊欄與熱門推薦）"""
    return page.evaluate("""() => {
        const mainContainer =
            document.querySelector('.search-result') ||
            document.querySelector('section.article-list') ||
            document.querySelector('main') ||
            document.body;

        const listItems = Array.from(mainContainer.querySelectorAll('ul.vertical-list > li, .articlebox-compact'));
        const seenIds = new Set();
        const items = [];

        function normalizeUrl(rawHref) {
            if (!rawHref) return '';
            const clean = rawHref.split('#')[0].split('?')[0].trim();
            if (clean.startsWith('http')) return clean;
            return 'https://www.chinatimes.com' + (clean.startsWith('/') ? '' : '/') + clean;
        }

        function isChinaTimesUrl(fullUrl) {
            try {
                const host = new URL(fullUrl).hostname.toLowerCase();
                return host === 'chinatimes.com' || host.endsWith('.chinatimes.com');
            } catch (e) {
                return false;
            }
        }

        if (listItems.length > 0) {
            for (const li of listItems) {
                if (li.closest('aside, .sidebar, [class*="hot"], [class*="rank"], [class*="recommend"]')) continue;

                const linkEl = li.querySelector('h3.title a[href], h3 a[href], a[href]');
                if (!linkEl) continue;

                const fullUrl = normalizeUrl(linkEl.getAttribute('href'));
                if (!isChinaTimesUrl(fullUrl)) continue;

                const idMatch = fullUrl.match(/\\/(\\d{14}-\\d+)/);
                const articleId = idMatch ? idMatch[1] : fullUrl;
                if (seenIds.has(articleId)) continue;

                const title = (linkEl.innerText || '').trim();
                if (!title) continue;
                seenIds.add(articleId);

                const timeEl = li.querySelector('time, .meta-info .date, .date');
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

        const anchors = Array.from(mainContainer.querySelectorAll('a[href]'));
        for (const a of anchors) {
            if (a.closest('aside, .sidebar, [class*="hot"], [class*="rank"], [class*="recommend"]')) continue;

            const fullUrl = normalizeUrl(a.getAttribute('href'));
            if (!isChinaTimesUrl(fullUrl)) continue;

            const idMatch = fullUrl.match(/\\/(\\d{14}-\\d+)/);
            if (!idMatch) continue;

            const articleId = idMatch[1];
            if (seenIds.has(articleId)) continue;

            const title = (a.innerText || '').trim();
            if (!title || title.length < 4) continue;
            seenIds.add(articleId);

            const card = a.closest('li, .articlebox-compact, article, div') || a.parentElement;
            const timeEl = card ? card.querySelector('time, .date') : null;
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
    """點擊下一頁按鈕，或直接透過 /search/{keyword}?page=N&chdtv 換頁"""
    next_selectors = [
        "ul.pagination li.page-item:not(.disabled) a:has-text('下一頁')",
        "ul.pagination li.page-item:not(.disabled) a:has-text('>')",
        "a[rel='next']",
        f"ul.pagination li.page-item:not(.disabled) a:has-text('{next_page_num}')",
    ]
    for sel in next_selectors:
        loc = page.locator(sel)
        if loc.count() > 0:
            try:
                loc.first.click(timeout=8000)
                page.wait_for_load_state("domcontentloaded", timeout=15000)
                time.sleep(random.uniform(4.5, 7.5))
                wait_if_cloudflare(page)
                return True
            except Exception:
                continue

    encoded_kw = urllib.parse.quote(keyword)
    next_url = f"https://www.chinatimes.com/search/{encoded_kw}?page={next_page_num}&chdtv"
    try:
        page.goto(next_url, wait_until="domcontentloaded", timeout=25000)
        time.sleep(random.uniform(4.5, 7.5))
        wait_if_cloudflare(page)
        return True
    except Exception:
        return False


def crawl_keyword_counts(page, context, keyword: str) -> Dict[int, int]:
    """針對單一關鍵字爬取中國時報站內搜尋，回傳 {月份(1~11): 筆數}"""
    month_counts: Dict[int, int] = {m: 0 for m in TARGET_MONTHS}
    seen_article_ids: Set[str] = set()
    now = datetime.datetime.now()

    encoded_kw = urllib.parse.quote(keyword)
    start_url = f"https://www.chinatimes.com/search/{encoded_kw}?chdtv"

    print(f"\n🔍 開始搜尋【{TARGET_SITE['name']}】關鍵字：「{keyword}」")
    page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
    time.sleep(random.uniform(3.0, 5.0))
    wait_if_cloudflare(page)

    try:
        page.wait_for_selector(".search-result, ul.vertical-list, .no-data", timeout=10000)
    except Exception:
        pass

    page_num = 1
    older_than_2026_streak = 0

    while page_num <= 80:
        wait_if_cloudflare(page)

        for _ in range(2):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(0.6)

        cards = extract_chinatimes_cards(page)
        if not cards:
            if page_num == 1:
                print(f"   ⚠️ 第 1 頁未偵測到任何文章卡片（目前網址：{page.url}）")
            break

        if page_num == 1:
            sample = cards[0]
            sample_date = parse_chinatimes_date(
                sample["url"], sample["datetimeAttr"], sample["timeText"], sample["cardText"], now
            )
            print(f"   📌 第 1 頁共 {len(cards)} 筆，首筆抽樣：{sample_date} | {sample['title'][:28]}...")

        new_items_in_page = 0
        for item in cards:
            aid = item["id"]
            if aid in seen_article_ids:
                continue
            seen_article_ids.add(aid)
            new_items_in_page += 1

            pub_date = parse_chinatimes_date(
                item["url"], item["datetimeAttr"], item["timeText"], item["cardText"], now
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
    """以原生方式啟動 Chrome（不含自動化特徵參數並保留 Cloudflare Cookie）"""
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
            # 斷點續爬：若該關鍵字 1~11 月皆已有數值則自動跳過
            if SKIP_COMPLETED_KEYWORDS:
                kw_rows = [
                    r for r in rows
                    if r.get("paper") == TARGET_SITE["name"] and r.get("keyword", "").strip() == kw
                ]
                if kw_rows and all(r.get("count", "").strip() != "" for r in kw_rows):
                    print(f"⏭️ 關鍵字「{kw}」已有資料，自動跳過")
                    continue

            month_counts = crawl_keyword_counts(page, context, kw)

            for r in rows:
                if r.get("paper") == TARGET_SITE["name"] and r.get("keyword", "").strip() == kw:
                    m_str = r.get("month", "").strip()
                    if m_str.isdigit() and int(m_str) in month_counts:
                        r["count"] = str(month_counts[int(m_str)])

            save_rows(OUTPUT_CSV, fieldnames, rows)
            rest_sec = random.uniform(8.0, 14.0)
            print(f"⏸️ 休息 {rest_sec:.1f} 秒後繼續下一個關鍵字...")
            time.sleep(rest_sec)

        if browser:
            browser.close()
        else:
            context.close()

    print(f"\n🎉 【{TARGET_SITE['name']}】全部完成，已儲存至 {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
