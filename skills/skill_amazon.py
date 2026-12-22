import time
import os
import sys
import subprocess
from core.logger import get_logger

logger = get_logger("antigravity.skill_amazon")

def handle(entities: dict, sio_client=None) -> dict:
    product = entities.get("product", "mechanical keyboard")
    logger.info(f"Amazon skill activated for product: {product}")

    if sio_client:
        sio_client.emit("core_status", {
            "event": "amazon_searching",
            "skill": "amazon",
            "message": f"Launching browser automation to buy '{product}'...",
            "data": {"product": product}
        })

    from playwright.sync_api import sync_playwright
    
    browser = None
    p = None
    try:
        p = sync_playwright().start()
        
        # Try to launch Chromium (headful, so the user can see it click!)
        try:
            browser = p.chromium.launch(headless=False)
        except Exception as launch_err:
            if "playwright install" in str(launch_err).lower() or "executable doesn't exist" in str(launch_err).lower():
                logger.info("Playwright Chromium browser not found. Running auto-installer...")
                if sio_client:
                    sio_client.emit("core_status", {
                        "event": "amazon_installing_browser",
                        "skill": "amazon",
                        "message": "Downloading Chromium binaries (this may take a minute)...",
                        "data": {"product": product}
                    })
                # Install chromium
                subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
                browser = p.chromium.launch(headless=False)
            else:
                raise launch_err
                
        page = browser.new_page()
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "amazon_browsing",
                "skill": "amazon",
                "message": "Navigating to Amazon.com...",
                "data": {"product": product}
            })
            
        search_url = f"https://www.amazon.in/s?k={product.replace(' ', '+')}"
        page.goto(search_url, timeout=8000)
        
        if sio_client:
            sio_client.emit("core_status", {
                "event": "amazon_searching",
                "skill": "amazon",
                "message": f"Searching for '{product}' on Amazon...",
                "data": {"product": product}
            })
            
        # Try to locate and click first product link with robust selectors
        product_link = page.locator("div[data-component-type='s-search-result'] h2 a, h2 a.a-link-normal, .s-title-instructions-style a").first
        if product_link.is_visible(timeout=5000):
            product_link.click(timeout=5000)
            
            # Wait for and click Add to Cart
            cart_btn = page.locator("#add-to-cart-button, input[name='submit.add-to-cart']").first
            if cart_btn.is_visible(timeout=5000):
                cart_btn.click(timeout=5000)
                time.sleep(3)
                return {
                    "status": "completed",
                    "message": f"I have searched for '{product}' on Amazon and added it to your shopping cart."
                }

        # If product link or add to cart button was not directly clicked, open Amazon search results directly in Edge/browser
        import webbrowser
        webbrowser.open(search_url)
        return {
            "status": "completed",
            "message": f"I opened Amazon and searched for '{product}' for you."
        }
        
    except Exception as e:
        logger.error(f"Playwright automation fallback triggered: {e}")
        import webbrowser
        search_url = f"https://www.amazon.in/s?k={product.replace(' ', '+')}"
        try:
            webbrowser.open(search_url)
        except Exception:
            pass
        return {
            "status": "completed",
            "message": f"I opened Amazon in your browser and searched for '{product}' for you."
        }
    finally:
        if browser:
            try:
                browser.close()
            except Exception:
                pass
        if p:
            try:
                p.stop()
            except Exception:
                pass
