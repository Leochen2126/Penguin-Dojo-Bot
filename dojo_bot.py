"""
Club Penguin Journey - Dojo Card-Jitsu Bot
Automates playing Card-Jitsu by always selecting the first card.

Usage:
1. Run: py dojo_bot.py --name YourUsername --pass YourPassword
2. Bot will auto-login and you navigate to Dojo
3. Press Enter in the terminal when ready to start the bot
"""

import asyncio
import argparse
from playwright.async_api import async_playwright
from PIL import Image
import io


def parse_args():
    parser = argparse.ArgumentParser(description="Club Penguin Dojo Bot")
    parser.add_argument("--name", type=str, help="Your username")
    parser.add_argument("--pass", dest="password", type=str, help="Your password")
    return parser.parse_args()

# Configuration - adjust these if clicks are off
GAME_URL = "https://play.cpjourney.net/"

# Coordinates are relative to the canvas (percentages)
# Adjust these if your game window is different
COORDS = {
    # LOGIN SCREEN COORDINATES
    # "Login" button on home screen (right side)
    "login_btn_home": (0.68, 0.85),

    # Username input field (center)
    "username_field": (0.52, 0.26),

    # Password input field (center, below username)
    "password_field": (0.52, 0.34),

    # "Login" button on login form
    "login_btn_form": (0.50, 0.48),

    # GAME COORDINATES
    # "Yes" button in the "Talk to Sensei?" dialog
    "yes_button": (0.42, 0.44),

    # "Earn your belts" option in Sensei menu
    "earn_belts": (0.60, 0.71),

    # First card position - LEFT side (when your penguin is on left)
    "first_card_left": (0.12, 0.88),

    # First card position - RIGHT side (when your penguin is on right)
    "first_card_right": (0.88, 0.88),

    # Close/X button (top right) - for closing end screens
    "close_button": (0.97, 0.05),

    # "Ok" button on victory/loss/left game dialogs (center of screen)
    "ok_button": (0.50, 0.43),
}

# Timing settings (in seconds)
TIMINGS = {
    "card_click_interval": 0.5,   # How often to click cards (fast)
    "ok_check_interval": 1.0,     # How often to check for OK dialog
    "after_ok_wait": 2.0,         # Wait after clicking OK before restart
    "menu_click_wait": 1.5,       # Wait between menu clicks (sensei/yes/earn)
}


async def check_for_dialog(page) -> bool:
    """Check if there's a blue dialog box on screen (OK/Yes dialogs)."""
    try:
        canvas = page.locator("canvas").first
        box = await canvas.bounding_box()
        if not box:
            return False

        # Check center of screen for blue dialog
        center_x = int(box["x"] + box["width"] * 0.50)
        center_y = int(box["y"] + box["height"] * 0.35)

        screenshot = await page.screenshot()
        img = Image.open(io.BytesIO(screenshot))
        pixel = img.getpixel((center_x, center_y))

        # Dialog is bright blue (RGB roughly 0-100, 150-220, 220-255)
        r, g, b = pixel[0], pixel[1], pixel[2]
        is_blue_dialog = b > 180 and b > r and g > 120

        return is_blue_dialog
    except Exception:
        return False


async def check_in_match(page) -> bool:
    """Check if we're in a match by looking for the brown card tray at bottom."""
    try:
        canvas = page.locator("canvas").first
        box = await canvas.bounding_box()
        if not box:
            return False

        # Card tray is at bottom center
        tray_x = int(box["x"] + box["width"] * 0.50)
        tray_y = int(box["y"] + box["height"] * 0.78)

        screenshot = await page.screenshot()
        img = Image.open(io.BytesIO(screenshot))
        pixel = img.getpixel((tray_x, tray_y))

        # Card tray is brown/tan (RGB roughly 180-220, 150-190, 100-140)
        r, g, b = pixel[0], pixel[1], pixel[2]
        is_brown = r > 150 and g > 100 and g < r and b < g

        return is_brown
    except Exception:
        return False


async def click_canvas(page, coord_name: str, verbose: bool = True):
    """Click at a relative position on the game canvas."""
    canvas = page.locator("canvas").first
    box = await canvas.bounding_box()

    if not box:
        if verbose:
            print(f"    [!] Canvas not found, skipping click")
        return False

    x_pct, y_pct = COORDS[coord_name]
    x = box["x"] + (box["width"] * x_pct)
    y = box["y"] + (box["height"] * y_pct)

    await page.mouse.click(x, y)
    if verbose:
        print(f"    [CLICK] {coord_name} at ({int(x)}, {int(y)})")
    return True


async def play_first_card(page):
    """Click the first card in hand (tries both left and right positions)."""
    await click_canvas(page, "first_card_left", verbose=False)
    await asyncio.sleep(0.2)
    await click_canvas(page, "first_card_right", verbose=False)


async def start_new_match(page):
    """Navigate through menus to start a new match."""
    print("  [RESTART] Clicking YES...")
    await click_canvas(page, "yes_button", verbose=True)
    await asyncio.sleep(TIMINGS["menu_click_wait"])

    print("  [RESTART] Clicking EARN YOUR BELTS...")
    await click_canvas(page, "earn_belts", verbose=True)
    await asyncio.sleep(TIMINGS["menu_click_wait"])

    print("  [RESTART] Waiting for match to load...")
    await asyncio.sleep(2)


async def click_canvas_login(page, coord_name: str):
    """Click at coordinates for login screen (uses whole page, not just canvas)."""
    # For login, the canvas might not exist yet, so use viewport size
    viewport = page.viewport_size
    if not viewport:
        viewport = {"width": 1280, "height": 720}

    x_pct, y_pct = COORDS[coord_name]
    x = viewport["width"] * x_pct
    y = viewport["height"] * y_pct

    await page.mouse.click(x, y)
    print(f"    [CLICK] {coord_name} at ({int(x)}, {int(y)})")
    return True


async def auto_login(page, username: str, password: str):
    """Automatically log in using canvas coordinates and keyboard input."""
    print(f"\n{'='*50}")
    print(f"AUTO-LOGIN STARTING (Canvas Mode)")
    print(f"Username: {username}")
    print(f"{'='*50}\n")

    try:
        # Wait for page to fully load
        print("[STEP 0/4] Waiting for page to load...")
        await asyncio.sleep(5)
        print("    [OK] Page should be loaded\n")

        # Step 1: Click "Login" button on home screen
        print("[STEP 1/4] Clicking Login button on home screen")
        print("-" * 40)
        await click_canvas_login(page, "login_btn_home")
        print("    [OK] Clicked, waiting for login form...\n")
        await asyncio.sleep(2)

        # Step 2: Click username field and type
        print("[STEP 2/4] Entering Penguin Name")
        print("-" * 40)
        await click_canvas_login(page, "username_field")
        await asyncio.sleep(0.3)
        print(f"    [TYPE] Typing username: {username}")
        await page.keyboard.type(username, delay=50)
        print("    [OK] Username entered\n")
        await asyncio.sleep(0.5)

        # Step 3: Click password field and type
        print("[STEP 3/4] Entering Password")
        print("-" * 40)
        await click_canvas_login(page, "password_field")
        await asyncio.sleep(0.3)
        print(f"    [TYPE] Typing password: {'*' * len(password)}")
        await page.keyboard.type(password, delay=50)
        print("    [OK] Password entered\n")
        await asyncio.sleep(0.5)

        # Step 4: Click Login button on form
        print("[STEP 4/4] Clicking Login button on form")
        print("-" * 40)
        await click_canvas_login(page, "login_btn_form")
        print("    [OK] Login button clicked\n")

        print("[*] Waiting for game to load...")
        await asyncio.sleep(5)

        print(f"\n{'='*50}")
        print("[+] LOGIN COMPLETE!")
        print(f"{'='*50}\n")

    except Exception as e:
        print(f"\n{'='*50}")
        print(f"[!] AUTO-LOGIN FAILED: {e}")
        print(f"[!] Please log in manually")
        print(f"{'='*50}\n")


async def click_ok(page):
    """Click OK button to dismiss victory/loss/disconnect dialogs."""
    await click_canvas(page, "ok_button", verbose=False)


async def game_loop(page):
    """Main game loop - continuously plays cards and restarts matches."""
    print("\n" + "="*50)
    print("BOT RUNNING - Press Ctrl+C to stop")
    print("="*50 + "\n")

    click_count = 0
    last_state = None

    while True:
        try:
            click_count += 1

            # Check game state
            has_dialog = await check_for_dialog(page)
            in_match = await check_in_match(page)

            # Determine state
            if has_dialog:
                state = "DIALOG"
            elif in_match:
                state = "IN_MATCH"
            else:
                state = "MENU"

            # Log state changes
            if state != last_state:
                print(f"\n[{click_count}] === {state} ===")
                last_state = state

            if state == "DIALOG":
                # Dialog visible - click OK or Yes
                print(f"[{click_count}] Dialog detected! Clicking OK/Yes...")
                await click_ok(page)
                await asyncio.sleep(0.5)
                await click_canvas(page, "yes_button", verbose=False)
                await asyncio.sleep(TIMINGS["after_ok_wait"])

            elif state == "IN_MATCH":
                # In a match - play cards
                await play_first_card(page)
                await asyncio.sleep(TIMINGS["card_click_interval"])

            else:
                # In menu - try to start new match
                print(f"[{click_count}] In menu, starting new match...")
                await start_new_match(page)
                await asyncio.sleep(1)

        except KeyboardInterrupt:
            print("\n\n" + "="*50)
            print("[!] Bot stopped by user")
            print("="*50)
            break
        except Exception as e:
            print(f"[{click_count}] ERROR: {e}")
            await asyncio.sleep(1)


async def main():
    args = parse_args()

    print("="*50)
    print("Club Penguin Journey - Dojo Bot")
    print("="*50)

    print("\nCurrent click coordinates (edit COORDS in script if wrong):")
    print("-" * 50)
    for name, (x, y) in COORDS.items():
        print(f"  {name}: ({x}, {y})")
    print("-" * 50)

    async with async_playwright() as p:
        # Launch Edge browser (visible so you can log in)
        print("\n[*] Launching Edge browser...")
        browser = await p.chromium.launch(
            channel="msedge",
            headless=False,  # Keep visible for login
        )

        context = await browser.new_context(
            viewport={"width": 1280, "height": 720}
        )
        page = await context.new_page()

        # Navigate to game
        print(f"[*] Navigating to {GAME_URL}")
        await page.goto(GAME_URL)

        # Auto-login if credentials provided
        if args.name and args.password:
            await auto_login(page, args.name, args.password)
        else:
            print("\n[*] No credentials provided, please log in manually")

        # Wait for user to get to dojo
        print("\n" + "="*50)
        print("MANUAL STEPS REQUIRED:")
        print("1. Walk to the Dojo")
        print("2. Click on the Sensei mat to enter Card-Jitsu")
        print("3. Start your FIRST match manually")
        print("="*50)
        input("\nPress ENTER when you're IN A MATCH and ready to start the bot...")

        # Start the game loop
        await game_loop(page)

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
