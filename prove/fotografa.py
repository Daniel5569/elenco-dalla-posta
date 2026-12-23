"""Fotografie delle pagine della prova, per i fogli da mostrare."""
from pathlib import Path

from playwright.sync_api import sync_playwright

P = Path("prove/risultati/pagine").resolve()
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for nome in ("sospesi", "documenti"):
        g = b.new_page(viewport={"width": 1000, "height": 900}, device_scale_factor=2)
        g.goto((P / f"{nome}.html").as_uri())
        g.screenshot(path=f"uscita/{nome}-intera.png", full_page=True)
        g.screenshot(path=f"uscita/{nome}.png")
        g.set_viewport_size({"width": 380, "height": 800})
        print(nome, "larghezza telefono ok:", g.evaluate("document.documentElement.scrollWidth<=380"))
    b.close()
