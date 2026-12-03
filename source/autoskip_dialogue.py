import os
from random import randint, uniform
from threading import Thread
from time import perf_counter, sleep
from typing import Union
from win32api import GetSystemMetrics  # type: ignore[import-untyped]

import math
import numpy
import cv2 # openCV uses BGR instead of RGB, so cvtColor is used.

import matplotlib
import matplotlib.pyplot as plt
import pyautogui
from pyautogui import getActiveWindowTitle, press, pixel  # type: ignore[import-untyped]
from pynput.keyboard import Key, KeyCode, Listener  # type: ignore[import-untyped]
from dotenv import find_dotenv, load_dotenv, set_key  # type: ignore[import-not-found]

# Initial setup
debug = False
img_debug = False
was_in_dialogue = False

os.system("cls")
os.chdir(os.path.dirname(os.path.abspath(__file__)))
load_dotenv()
print("\n" + "=" * 60)
print("  GENSHIN IMPACT - DIALOGUE AUTO-SKIPPER")
print("=" * 60)
print("  Version 1.0 | Keyboard & Mouse Edition")
print("=" * 60 + "\n")

# unlock speed
pyautogui.MINIMUM_DURATION = 0
pyautogui.MINIMUM_SLEEP = 0
pyautogui.PAUSE = 0
pyautogui.FAILSAFE = False # Disable Failsafe triggered from mouse moving to corner of screen

RGB = {
    "WHITE": (255, 255, 255),
    "PLAYING_ICON": (236, 229, 216),
}

COORDS = {
    "gamepad": {
        "default": {}
    },
    "mnk": {
        "default": {
            "PLAYING_ICON_X": ("width_adjust", 200),
            "PLAYING_ICON_Y": ("height_adjust", 50),

            "DIALOGUE_ICON_X": ("width_adjust", 1301),
            "DIALOGUE_ICON_LOWER_Y": ("height_adjust", 808),
            "DIALOGUE_ICON_HIGHER_Y": ("height_adjust", 790),

            "LOADING_SCREEN_X": ("width_adjust", 1200),
            "LOADING_SCREEN_Y": ("height_adjust", 700)
        },
        "wide_screen": {
            "PLAYING_ICON_X": ("get_position_left", 84, 230),

            "DIALOGUE_ICON_X": ("get_position_right", 1301, 2770, 0.02),
            "DIALOGUE_ICON_LOWER_Y": ("height_adjust", 810),
            "DIALOGUE_ICON_HIGHER_Y": ("height_adjust", 792)
        },
        (2880, 1800): {
            "PLAYING_ICON_X": ("static", 126),

            "DIALOGUE_ICON_X": ("static", 1947),
            "DIALOGUE_ICON_LOWER_Y": ("static", 1370),
            "DIALOGUE_ICON_HIGHER_Y": ("static", 1260)
        }
    }
}

def distance(x: tuple[int], y: tuple[int]) -> float:
    return math.sqrt((x[0]-y[0])**2+(x[1]-y[1])**2)
def median(x: list[float]) -> float:
    length = len(x)
    mid = int(length // 2)

    x = sorted(x)
    if length % 2 == 1:
        return x[mid]
    else:
        return (x[mid - 1] + x[mid]) / 2
def width_adjust(x: int) -> int:
    """Adjust variables to the width of the screen."""
    return int(x / 1920 * SCREEN_WIDTH)


def height_adjust(y: int) -> int:
    """Adjust variables to the height of the screen."""
    return int(y / 1080 * SCREEN_HEIGHT)


def get_position_right(
    hdpos_x: int, doublehdpos_x: int, SCREEN_WIDTH: int, extra: float
) -> int:
    """
    Use this if the pixel is bound to the right side.
    Calculates the distance of the pixel from the right side of the screen. Returns position of pixel on x.
    """
    if SCREEN_WIDTH <= 3840:  # above 3840 we need an extra multiplier
        extra = 0
    diff = doublehdpos_x - hdpos_x
    change_per_pixel = diff / 1920
    screen_diff = SCREEN_WIDTH - 1920
    extra_pixels = screen_diff * (change_per_pixel + extra)
    position = int(hdpos_x + extra_pixels)
    return position


def get_position_left(hdpos_x: int, doublehdpos_x: int, SCREEN_WIDTH: int) -> int:
    """
    Use this if the pixel is bound to the left side.
    Calculates the distance of the pixel from the left side of the screen. Returns position of pixel on x
    """
    diff = doublehdpos_x - hdpos_x
    change_per_pixel = diff / 1920
    screen_diff = SCREEN_WIDTH - 1920
    extra_pixels = screen_diff * change_per_pixel
    position = int(hdpos_x + extra_pixels)
    return position


# Check if screen is 16:9 ratio
def is_screen_default_ratio() -> bool:
    if SCREEN_WIDTH > 1920 and float(int(SCREEN_HEIGHT) / int(SCREEN_WIDTH)) != float(0.5625):
        return False
    else:
        return True


def get_pixel(device: str, res: tuple[int,int], name: str):
    base = COORDS[device]["default"]
    override: dict = {}
    if res in COORDS[device]:
        override = COORDS[device].get(res, {})
    elif not is_screen_default_ratio():
        override = COORDS[device].get("wide_screen", {})

    merged = {**base, **override}

    if merged[name][0] == "width_adjust":
        return width_adjust(merged[name][1])
    if merged[name][0] == "height_adjust":
        return height_adjust(merged[name][1])
    if merged[name][0] == "get_position_left":
        x = get_position_left(merged[name][1], merged[name][2], res[0])
        if x > 231:
            x = 230
        return x
    if merged[name][0] == "get_position_right":
        return get_position_right(merged[name][1], merged[name][2], res[0], merged[name][3])
    if merged[name][0] == "static":
        return merged[name][1]

    raise ValueError(f"Unknown coord handler: {merged[name][0]} for {device}.{name}")



# Check if either screen dimension is missing from .env
if os.environ.get("WIDTH", "") == "" or os.environ.get("HEIGHT", "") == "" or os.environ.get("CONFIRM_BUTTON", "") == "" or os.environ.get("DEVICE", "") == "":
    # Detect and set screen dimensions
    SCREEN_WIDTH = GetSystemMetrics(0)
    SCREEN_HEIGHT = GetSystemMetrics(1)
    CONFIRM_BUTTON = "f" # F by default
    DEVICE = "mnk" # mouse n keyboard by default

    print(f"  Resolution: {SCREEN_WIDTH}x{SCREEN_HEIGHT}\n")

    #while True:
    #    temp_conf_device = str(input("Select device!\n1: Mouse and keyboard\n2: gamepad (xbox, dualshock) UNDER DEVELOPMENT\nEnter the number of your chosen device type: "))
    #    if temp_conf_device == "1":
    #        DEVICE = "mnk"
    #        break
    #    elif temp_conf_device == "2":
    #        DEVICE = "gamepad"
    #        break
    #    else:
    #        print("Incorrect format. Make sure it's only 1 character.")

    while True:
        temp_conf_btn = str(input("Enter your in game interaction key (f.e: F):"))
        if len(temp_conf_btn) == 1:
            CONFIRM_BUTTON = str(temp_conf_btn.lower())
            break
        else:
            print("Incorrect format. Make sure it's only 1 character.")

    # Write changes to .env file
    dotenv_file = find_dotenv()
    if dotenv_file:
        set_key(dotenv_file, "WIDTH", str(SCREEN_WIDTH), quote_mode="never")
        set_key(dotenv_file, "HEIGHT", str(SCREEN_HEIGHT), quote_mode="never")
        set_key(dotenv_file, "CONFIRM_BUTTON", str(CONFIRM_BUTTON), quote_mode="never")
        set_key(dotenv_file, "DEVICE", str(DEVICE), quote_mode="never")
    else:
        # Create .env file if it doesn't exist
        with open(".env", "w") as f:
            f.write(f"WIDTH={SCREEN_WIDTH}\n")
            f.write(f"HEIGHT={SCREEN_HEIGHT}\n")
            f.write(f"CONFIRM_BUTTON={CONFIRM_BUTTON}\n")
            f.write(f"DEVICE={DEVICE}\n")
else:
    # Read screen dimensions from .env
    width_str = os.getenv("WIDTH")
    height_str = os.getenv("HEIGHT")
    if width_str is None or height_str is None:
        raise ValueError("WIDTH or HEIGHT environment variable is None")
    SCREEN_WIDTH = int(width_str)
    SCREEN_HEIGHT = int(height_str)

    CONFIRM_BUTTON = os.getenv("CONFIRM_BUTTON")
    DEVICE = os.getenv("DEVICE")

    print(f"Current resolution: {SCREEN_WIDTH}x{SCREEN_HEIGHT}\nChosen device: {DEVICE}\nCurrent interaction key: {CONFIRM_BUTTON}")

res = (SCREEN_WIDTH, SCREEN_HEIGHT)


def random_f_key_interval() -> float:
    """
    Return a random interval between F key presses using original timing.
    Most of the time: 0.12-0.18 seconds
    Sometimes (1 in 6 chance): 0.18-0.2 seconds for variation
    :return: A random interval in seconds (same as original script)
    """
    return uniform(0.06, 0.09) if randint(1, 15) == 15 else uniform(0.027, 0.054)


def should_take_break() -> bool:
    """
    Determine if we should take an occasional break.
    1 in 25 chance (4%) of taking a break.
    :return: True if we should take a break
    """
    return randint(1, 50) == 1


def take_random_break() -> float:
    """
    Take a random break between 3-8 seconds.
    :return: Duration of the break in seconds
    """
    break_duration = uniform(0.5, 2)
    print(f"  Taking a {break_duration:.1f}s break...")
    return break_duration


class MainStatus:
    """Class to hold the status of the main loop."""

    def __init__(self) -> None:
        self.status: str = "pause"


main_status = MainStatus()


def on_press(key: Union[Key, KeyCode, None]) -> None:
    """
    Start, stop, or exit the program based on the key pressed.
    :param key: The key pressed.
    :return: None
    """
    key_pressed = str(key)

    if key_pressed == "Key.f8":
        main_status.status = "run"
        print("\n" + "=" * 50)
        print("  STATUS: RUNNING")
        print("  Auto-skip is now ACTIVE")
        print("=" * 50 + "\n")
    elif key_pressed == "Key.f9":
        main_status.status = "pause"
        print("\n" + "=" * 50)
        print("  STATUS: PAUSED")
        print("  Auto-skip is now INACTIVE")
        print("=" * 50 + "\n")
    elif key_pressed == "Key.f12":
        main_status.status = "exit"
        print("\n" + "=" * 50)
        print("  Shutting down... Goodbye!")
        print("=" * 50 + "\n")
        exit()



def main() -> None:
    global debug
    global was_in_dialogue
    def is_in_image(img, templates, threshold = 0.6) -> bool:
        confidence = match_confidence(img, templates)
        return confidence >= threshold, confidence
    
    def match_confidence(img, templates) -> float:
        """
        Finds template (can have transparent pixels) in image
        with [threshold] confidence.
        """
        correlations = []

        for template in templates: # array of template imgs

            hh, ww = template.shape[:2]

            # extract template base image and alpha channel and make alpha 3 channels
            base = template[:,:,0:3]
            alpha = template[:,:,3]
            #alpha = cv2.merge([alpha,alpha,alpha])

            img = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            
            img_mask = cv2.inRange(img, numpy.array([25/2, 100, 70]), numpy.array([55/2, 255, 255]))
            img = cv2.cvtColor(img, cv2.COLOR_HSV2BGR)
            img = cv2.bitwise_and(img, img, mask=img_mask)

            base = cv2.cvtColor(base, cv2.COLOR_BGR2HSV)
            base_mask = cv2.inRange(base, numpy.array([25/2, 100, 70]), numpy.array([55/2, 255, 255]))
            base = cv2.cvtColor(base, cv2.COLOR_HSV2BGR)
            base = cv2.bitwise_and(base, base, mask=base_mask)

            
            img_mask = cv2.GaussianBlur(img_mask, (3, 3), 0)
            base_mask = cv2.GaussianBlur(base_mask, (3, 3), 0)

            
            if img_debug:
                fig, (ax1, ax2) = plt.subplots(2)
                fig.suptitle('Axes values are scaled individually by default')
                ax1.imshow(img)
                ax2.imshow(base)
                plt.show()


            # WHAT
            '''img_grad_x = cv2.Sobel(img, cv2.CV_64F, 1, 0)
            img_grad_y = cv2.Sobel(img, cv2.CV_64F, 0, 1)'''
            img_grad = cv2.Canny(img, 50, 150)
            #img_grad = cv2.magnitude(img_grad_x, img_grad_y)
            #img_grad = cv2.convertScaleAbs(img_grad)


            '''base_grad_x = cv2.Sobel(base, cv2.CV_64F, 1, 0)
            base_grad_y = cv2.Sobel(base, cv2.CV_64F, 0, 1)'''

            base_grad = cv2.Canny(base, 50, 150)
            #base_grad = cv2.magnitude(base_grad_x, base_grad_y)
            #base_grad = cv2.convertScaleAbs(base_grad)


            if img_debug:
                fig, (ax1, ax2) = plt.subplots(2)
                fig.suptitle('Axes values are scaled individually by default')
                ax1.imshow(img_grad)
                ax2.imshow(base_grad)
                plt.show()

            img_grad = (img_grad / 255).astype(numpy.float32)
            base_grad = (base_grad / 255).astype(numpy.float32)
            
            # do masked template matching and save correlation image
            func = cv2.TM_SQDIFF#TM_CCORR_NORMED
            #correlation = cv2.matchTemplate(img, base, func, mask=alpha)
            
            _, mask = cv2.threshold(base_grad, 30/255, 255/255, cv2.THRESH_BINARY)
            correlation = cv2.matchTemplate(img_grad, base_grad, func, mask=mask)

            
            # use threshold to get all matches
            # loc = numpy.where(correlation >= threshold)
            # loc = numpy.array(loc).flatten()
            minMax = cv2.minMaxLoc(correlation)
            if True and debug:
                print(minMax)

            max_correlation = 1 - minMax[0]/150
            coords = minMax[2]
            #distance(coords, (-1, 56))
            if min(distance(coords, (6, 6.5)), distance(coords, (6, 30.5))) > 3:
                max_correlation = 0
            correlations.append(max_correlation)
        avg_confidence = sum(correlations)/len(correlations)

        if not (avg_confidence > 0 and avg_confidence < 1): # bandaid fix for invalid vals
            avg_confidence = 0
        #print(correlations, avg_confidence)
        return avg_confidence

    def pixel_difference(a, b) -> int:
        return abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
    
    """
    Automatically press F key when dialogue is detected in Genshin Impact.
    Uses original dialogue detection logic but replaces clicks with F key presses.
    Includes random delays and occasional breaks for natural behavior.
    :return: None
    """

    def is_genshin_impact_active() -> bool:
        """Check if Genshin Impact is the active window."""
        title = getActiveWindowTitle()
        return bool(title == "Genshin Impact")

    def is_dialogue_playing() -> bool:
        """Check if dialogue is currently playing (autoplay button visible)."""
        try:
            current_pixel = pixel(get_pixel(DEVICE, res, "PLAYING_ICON_X"), get_pixel(DEVICE, res, "PLAYING_ICON_Y"))
            if all(e == RGB["PLAYING_ICON"] for e in [current_pixel, pixel(230, 50)]) and pixel_difference(pixel(220, 47), (64, 66, 78)) < 20: #and all(e != RGB["PLAYING_ICON"] for e in [pixel(180, 50), pixel(210, 85)]):
                return True
            if all(pixel_difference(e, RGB["PLAYING_ICON"]) < 25 for e in [pixel(280, 38), pixel(305, 57)]) and pixel_difference(pixel(280, 48), (64, 66, 78)) < 25:
                return True
        except Exception:
            pass
            # return False
        #pyautogui.locateOnScreen("advance-nobg.png", confidence=0.7, region=(900, 1000, 100, 50))
        #pyautogui.locateOnScreen("advance2-nobg.png", confidence=0.7, region=(900, 1000, 100, 50))
        #return False


        """
        Backup: Scan the screen to reliably check if the yellow diamond 'advance' icon is at bottom center of screen.
        This is used to advance through black screen messages, and special skippable animations introduced in Luna 8 (v6.8).
        Slightly slower skipping, but still works.
        """
        
        templates = [
            cv2.imread('images/advance.png', cv2.IMREAD_UNCHANGED),
            #cv2.imread('images/advance2.png', cv2.IMREAD_UNCHANGED),
            #cv2.imread('images/advance3-nobg2.png', cv2.IMREAD_UNCHANGED),
            #cv2.imread('images/advance-nobg2.png', cv2.IMREAD_UNCHANGED),
            #cv2.imread('images/advance2-nobg2.png', cv2.IMREAD_UNCHANGED),
            #removing cuz this image sucks for this task
            #cv2.imread('images/advance3-nobg2.png', cv2.IMREAD_UNCHANGED),
        ]
        values = []

        screen = pyautogui.screenshot(region=(940, 1000, 40, 80))
        arr = numpy.array(screen)
        img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


        values.append(is_in_image(img, templates))

        #num_detections = len(list(filter(None, bools)))

        # check beside it to reduce false positives
        screen = pyautogui.screenshot(region=(940+40, 1000, 40, 80))
        arr = numpy.array(screen)
        img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        
        values.append(is_in_image(img, templates))

        screen = pyautogui.screenshot(region=(940-40, 1000, 40, 80))
        arr = numpy.array(screen)
        img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        
        values.append(is_in_image(img, templates))

        screen = pyautogui.screenshot(region=(940, 1000-80, 40, 80))
        arr = numpy.array(screen)
        img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        
        values.append(is_in_image(img, templates))

        positive = values[0][0]
        falsepositive = any([e[0] for e in [f for f in values[1:]]])# values[1][0] or values[2][0]

        others = [e[1] for e in [f for f in values[1:]]]
        avg_others = sum(others)/len(others)
        
        print(values) if debug else None
        if positive and not falsepositive: #and values[0][1] - 0.06 > avg_others and values[0][1] - 0.05 > max(others):
            return True
        if values[0][1] >= 0.4 and values[0][1] - 0.2 > avg_others and values[0][1] - 0.1 > median(others) and values[0][1] > max(others):
            return True
        
        if values[0][1] >= 0.4 and not was_in_dialogue:
            print("Near miss (false positive) detection")
        return False
        


        #### old code
        try:
            hi = pyautogui.locateOnScreen("images/advance-nobg.png", confidence=0.7, region=(900, 1000, 100, 50))
            return True
        except Exception as e:
            pass

        try:
            hi = pyautogui.locateOnScreen("images/advance2-nobg2.png", confidence=0.7, region=(900, 1000, 100, 50))
            return True
        except Exception as e:
            pass

        return False

    def is_dialogue_option_available() -> bool:
        """Check if dialogue options are available."""
        try:
            # Confirm loading screen is not white
            if pixel(get_pixel(DEVICE, res, "LOADING_SCREEN_X"), get_pixel(DEVICE, res, "LOADING_SCREEN_Y")) == RGB["WHITE"] and pixel(170, 50) != RGB["WHITE"]:
                return False

            # Check if lower dialogue icon pixel is white
            if pixel(get_pixel(DEVICE, res, "DIALOGUE_ICON_X"), get_pixel(DEVICE, res, "DIALOGUE_ICON_LOWER_Y")) == RGB["WHITE"]:
                return True

            # Check if higher dialogue icon pixel is white
            if pixel(get_pixel(DEVICE, res, "DIALOGUE_ICON_X"), get_pixel(DEVICE, res, "DIALOGUE_ICON_HIGHER_Y")) == RGB["WHITE"]:
                return True

            return False
        except Exception:
            return False

    
    main_status.status = "pause"
    last_f_press = 0.0
    next_f_interval = random_f_key_interval()

    # Break tracking
    last_break_check = perf_counter()
    break_check_interval = 30.0  # Check for breaks every 30 seconds

    print("\n" + "=" * 60)
    print("  READY TO START")
    print("=" * 60)
    print("  Controls:")
    print("    [F8]  - Start Auto-Skip")
    print("    [F9]  - Pause Auto-Skip")
    print("    [F12] - Exit Program")
    print("=" * 60)
    print("\n  Waiting for input...\n")

    i = 0
    while True:
        current_time = perf_counter()

        # Handle pause state
        while main_status.status == "pause":
            sleep(0.5)
            current_time = perf_counter()  # Update time after pause
            last_f_press = current_time  # Reset timing after pause

        # Handle exit
        if main_status.status == "exit":
            break

        # Only proceed if Genshin Impact is active
        if not is_genshin_impact_active():
            sleep(0.5)
            continue

        
        #print(pixel(get_pixel(DEVICE, res, "LOADING_SCREEN_X"), get_pixel(DEVICE, res, "LOADING_SCREEN_Y")))

        # Check if dialogue is active (either playing or options available)
        try:
            dialogue_active = is_dialogue_playing()
            options_available = is_dialogue_option_available()
        except:
            dialogue_active = False
            options_available = False

        if not dialogue_active:
            if was_in_dialogue:
                print('Out of Dialogue')
            was_in_dialogue = False
            sleep(0.1)
            continue
        
        if not was_in_dialogue:
            press('esc') # exit out of current screen if false positive as a safeguard against unwanted actions
            print('In Dialogue...')
        was_in_dialogue = True

        # Check active again just in case
        if not is_genshin_impact_active():
            sleep(0.5)
            continue
        

        # Check if it's time for an occasional break
        if current_time - last_break_check > break_check_interval:
            last_break_check = current_time
            if should_take_break():
                break_duration = take_random_break()
                sleep(break_duration)
                # Reset timing after break
                last_f_press = perf_counter()
                next_f_interval = random_f_key_interval()
                continue

        # Check if it's time to press F
        if current_time - last_f_press >= next_f_interval:
            try:
                if not options_available:
                    i += 1
                    key = ["f", "space"][i % 2]
                    press(key)
                else:
                    press(CONFIRM_BUTTON)
            except Exception as e:
                print(f"\n  Error pressing {CONFIRM_BUTTON} key: {e}")

            # Set up next F press timing
            last_f_press = current_time
            next_f_interval = random_f_key_interval()

        # Small sleep to prevent excessive CPU usage (removed due to delays.)


if __name__ == "__main__":
    Thread(target=main).start()

    with Listener(on_press=on_press) as listener:
        listener.join()
