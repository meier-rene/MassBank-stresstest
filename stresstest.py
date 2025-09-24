import asyncio
from playwright.async_api import async_playwright
import os
import aiofiles
import aiohttp
from xml.etree import ElementTree
import random

START_URL = "https://msbi.ipb-halle.de/MassBank3/"
SITEMAP_URL = "https://msbi.ipb-halle.de/MassBank3/sitemap.xml"
OUTPUT_DIR = "downloaded_pages"
EXCLUDE_LINKS = {
    "https://msbi.ipb-halle.de/MassBank3/",
    "https://msbi.ipb-halle.de/MassBank3/search",
    "https://msbi.ipb-halle.de/MassBank3/content",
    "https://msbi.ipb-halle.de/MassBank3/documentation",
    "https://msbi.ipb-halle.de/MassBank3/news",
    "https://msbi.ipb-halle.de/MassBank3/about"
}

async def fetch_sitemap_links(sitemap_url):
    async with aiohttp.ClientSession() as session:
        async with session.get(sitemap_url) as response:
            if response.status == 200:
                xml_content = await response.text()
                tree = ElementTree.fromstring(xml_content)
                sitemap_urls = [elem.text.strip() for elem in tree.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}sitemap/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
                all_links = []
                for sitemap in sitemap_urls:
                    print(f"Sitemap gefunden: {sitemap}")
                    if "_misc" in sitemap:
                        print(f"Überspringe _misc Sitemap: {sitemap}")
                    else:
                        async with session.get(sitemap) as sitemap_response:
                            if sitemap_response.status == 200:
                                sitemap_content = await sitemap_response.text()
                                sitemap_tree = ElementTree.fromstring(sitemap_content)
                                links = [elem.text.strip() for elem in sitemap_tree.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
                                print(f"Links aus {sitemap}: {len(links)}")
                                all_links.extend(links)
                            else:
                                print(f"Fehler beim Abrufen der Sitemap: {sitemap_response.status}")
                print(f"Gesamt gefundene Links: {len(all_links)}")
                return all_links
            else:
                print(f"Fehler beim Abrufen der Sitemap-Index-Datei: {response.status}")
                return []

async def save_page(content, filename):
    async with aiofiles.open(os.path.join(OUTPUT_DIR, filename), "w", encoding="utf-8") as f:
        await f.write(content)
    print(f"Seite gespeichert: {filename}")

async def run():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    sitemap_links = await fetch_sitemap_links(SITEMAP_URL)
    random.shuffle(sitemap_links)
    visited = set()

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for i, link in enumerate(sitemap_links):
            if link in EXCLUDE_LINKS:
                continue
            if link.startswith(START_URL) and link not in visited:
                visited.add(link)
                print(f"Verarbeite Link: {link}")
                try:
                    page = await browser.new_page()
                    await page.goto(link, timeout=300000, wait_until="networkidle")
                    content = await page.content()
                    await save_page(content, f"page_{i}.html")
                    sub_links = await page.eval_on_selector_all("a", "elements => elements.map(a => a.href)")
                    await page.close()
                    for j, sub_link in enumerate(sub_links):
                        if sub_link in EXCLUDE_LINKS:
                            continue
                        if sub_link.startswith(START_URL) and sub_link not in visited:
                            visited.add(sub_link)
                            print(f"Verarbeite Unterlink: {sub_link}")
                            try:
                                sub_page = await browser.new_page()
                                await sub_page.goto(sub_link, timeout=300000, wait_until="networkidle")
                                sub_content = await sub_page.content()
                                await save_page(sub_content, f"sub_page_{i}_{j}.html")
                                await sub_page.close()
                            except Exception as e:
                                print(f"Fehler bei Unterlink {sub_link}: {e}")
                except Exception as e:
                    print(f"Fehler bei Link {link}: {e}")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(run())