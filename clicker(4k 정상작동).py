# -----------------------------------------------------------------------------
# 자동화 스크립트: Gomzi Clicker (True Final Version - Learn Once, Use Forever)
# -----------------------------------------------------------------------------

import pyautogui
# [수정] PyAutoGUI Fail-Safe 비활성화
pyautogui.FAILSAFE = False

import time
import os
import sys
from screeninfo import get_monitors
import cv2
import numpy as np
import ctypes
import mss

# --- .exe 리소스 경로 해결 함수 ---
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# --- 설정 ---
class Settings:
    IMAGE_FOLDER = 'images_base'
    CLICK_BUTTON_NAMES = ["1.png", "2.png", "3.png", "4.png", "12.png", "13.png"]
    WARNING_IMAGE_NAME = "11.png"
    EXCEPTION_CANCEL_NAME = "exception_cancel.png"
    EXCEPTION_PLAY_NAME = "exception_play.png"
    CONFIDENCE = 0.7
    FULL_RESIZE_RANGE = np.arange(0.39, 1.41, 0.05)
    SEARCH_INTERVAL = 2
    POST_CLICK_DELAY = 5
    MOUSE_MOVE_INTERVAL = 60

# --- 런타임 상태 ---
class RuntimeState:
    # [수정] 스케일 학습을 위해 successful_scale 변수를 복원합니다.
    successful_scale = None
    is_recovering_from_warning = False

# --- mss 객체 전역 생성 ---
sct = mss.mss()

# --- 기능 함수 정의 ---
def select_monitor():
    # (수정 없음)
    monitors = get_monitors()
    if not monitors: print("❌ 모니터를 찾을 수 없습니다."); sys.exit()
    print("🖥️ 사용 가능한 모니터 목록:")
    for i, m in enumerate(monitors):
        primary_str = " (주 모니터)" if m.is_primary else ""
        print(f"  [{i+1}] {m.width}x{m.height} at ({m.x}, {m.y}){primary_str}")
    if len(monitors) == 1: print("\n▶ 1개의 모니터가 감지되어 자동으로 선택합니다."); return monitors[0]
    while True:
        try:
            choice = int(input("\n▶ 자동화를 실행할 모니터 번호를 입력하세요: "))
            if 1 <= choice <= len(monitors): return monitors[choice - 1]
            else: print(f"   잘못된 번호입니다. 1부터 {len(monitors)} 사이의 숫자를 입력해주세요.")
        except ValueError: print("   숫자만 입력해주세요.")

def find_image_with_resizing(template_path, region, confidence, force_full_scan=False):
    """[수정] 최초 한 번만 학습하고, 이후에는 학습된 값으로 고정하여 탐색합니다."""
    if not os.path.exists(template_path):
        return None, 0.0

    # [수정] 학습 로직 복원
    if force_full_scan or RuntimeState.successful_scale is None:
        current_resize_range = Settings.FULL_RESIZE_RANGE
    else:
        s = RuntimeState.successful_scale
        current_resize_range = np.array([s - 0.05, s, s + 0.05])
    
    pyautogui.moveTo(0, 0)
    monitor_coords = {"top": region[1], "left": region[0], "width": region[2], "height": region[3]}
    sct_img = sct.grab(monitor_coords)
    screen_img = cv2.cvtColor(np.array(sct_img), cv2.COLOR_BGRA2BGR)
    template_img = cv2.imread(template_path)
    if template_img is None: return None, 0.0

    best_match = {'max_val': -1, 'max_loc': None, 'scale': 1.0}

    for scale in current_resize_range:
        w, h = template_img.shape[1], template_img.shape[0]
        new_w, new_h = int(w * scale), int(h * scale)
        if new_w <= 0 or new_h <= 0 or new_w > screen_img.shape[1] or new_h > screen_img.shape[0]: continue
        resized_template = cv2.resize(template_img, (new_w, new_h), interpolation=cv2.INTER_AREA)
        result = cv2.matchTemplate(screen_img, resized_template, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
        if max_val > best_match['max_val']: best_match.update({'max_val': max_val, 'max_loc': max_loc, 'scale': scale})

    if best_match['max_val'] >= confidence:
        # [수정] 학습 및 메시지 출력 로직 복원
        if RuntimeState.successful_scale is None:
            RuntimeState.successful_scale = best_match['scale']
            print(f"✨ 최적 스케일 [{RuntimeState.successful_scale:.2f}]을 찾았습니다! 이후 탐색은 이 스케일로 고정됩니다.")
        
        top_left = best_match['max_loc']
        w, h = template_img.shape[1], template_img.shape[0]
        scaled_w, scaled_h = int(w * best_match['scale']), int(h * best_match['scale'])
        center_x = region[0] + top_left[0] + scaled_w // 2
        center_y = region[1] + top_left[1] + scaled_h // 2
        return (center_x, center_y), best_match['max_val']
    
    return None, 0.0

# (check_for_warning, handle_toc_warning, recover_and_play, find_and_click_button, prevent_sleep 함수는 수정 없음)
def check_for_warning(search_region):
    warning_path = resource_path(os.path.join(Settings.IMAGE_FOLDER, Settings.WARNING_IMAGE_NAME))
    location, conf = find_image_with_resizing(warning_path, search_region, Settings.CONFIDENCE, force_full_scan=True)
    if location: print(f"🚨 [{Settings.WARNING_IMAGE_NAME}] 에서 경고 감지 (신뢰도: {conf:.2f}) → 프로그램 종료"); sys.exit()

def handle_toc_warning(search_region):
    cancel_path = resource_path(os.path.join(Settings.IMAGE_FOLDER, Settings.EXCEPTION_CANCEL_NAME))
    location, conf = find_image_with_resizing(cancel_path, search_region, Settings.CONFIDENCE, force_full_scan=True)
    if location:
        print("🛠️ '목차 경고' 발견! '취소' 버튼을 클릭합니다...")
        pyautogui.click(location); RuntimeState.is_recovering_from_warning = True
        print("...상태 변경: 영상 재개가 필요합니다."); time.sleep(2); return True
    return False

def recover_and_play(search_region):
    play_path = resource_path(os.path.join(Settings.IMAGE_FOLDER, Settings.EXCEPTION_PLAY_NAME))
    location, conf = find_image_with_resizing(play_path, search_region, Settings.CONFIDENCE)
    if location:
        print("▶️ 복구 절차에 따라 '재생' 버튼을 클릭합니다...")
        pyautogui.click(location); RuntimeState.is_recovering_from_warning = False
        print("...상태 정상화: 다시 '다음' 버튼을 찾습니다."); time.sleep(2); return True
    return False

def find_and_click_button(search_region):
    for image_name in Settings.CLICK_BUTTON_NAMES:
        image_path = resource_path(os.path.join(Settings.IMAGE_FOLDER, image_name))
        location, conf = find_image_with_resizing(image_path, search_region, Settings.CONFIDENCE)
        if location:
            print(f"✓ [{image_name}] 에서 버튼 발견 (신뢰도: {conf:.2f}) → 클릭!")
            pyautogui.click(location); time.sleep(Settings.POST_CLICK_DELAY); return True
    return False

def prevent_sleep(last_pos, last_move_time):
    current_time = time.time(); current_pos = pyautogui.position()
    if current_time - last_move_time > Settings.MOUSE_MOVE_INTERVAL:
        if current_pos == last_pos:
            pyautogui.move(1, 1, duration=0.1); pyautogui.move(-1, -1, duration=0.1)
            print("🖱️ 사용자 입력 없음 → 마우스 살짝 움직임 (절전 방지)")
        else:
            print("🙌 사용자 입력 감지됨 → 마우스 유지")
        return pyautogui.position(), current_time
    return current_pos, last_move_time

# --- 메인 실행부 ---
def main():
    try:
        if sys.platform == "win32":
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception as e:
        print(f"⚠️ DPI 인식 설정에 실패했습니다: {e}")

    target_monitor = select_monitor()
    search_region = (target_monitor.x, target_monitor.y, target_monitor.width, target_monitor.height)
    print(f"\n✅ {target_monitor.width}x{target_monitor.height} 모니터에서 자동화를 시작합니다.")
    print("▶ 자동화 시작. Ctrl+C로 종료하세요.\n")
    
    last_mouse_pos = pyautogui.position(); last_mouse_move = time.time()
    
    try:
        while True:
            check_for_warning(search_region)
            if handle_toc_warning(search_region): continue
            if RuntimeState.is_recovering_from_warning:
                if recover_and_play(search_region): continue
                else: print("...영상 재개를 위해 '재생' 버튼을 찾는 중...")
            
            if not RuntimeState.is_recovering_from_warning:
                if find_and_click_button(search_region):
                    last_mouse_pos = pyautogui.position(); last_mouse_move = time.time()
                    continue
                else:
                    # [최종 수정] 재학습 로직을 완전히 제거합니다.
                    # 이제 버튼을 못 찾아도, 학습된 스케일 값은 그대로 유지됩니다.
                    if RuntimeState.successful_scale:
                        print(f"…다음 버튼 없음 (고정 스케일 {RuntimeState.successful_scale:.2f} 기준). 재탐색...")
                    else:
                        print("…다음 버튼 없음. 최적 스케일 탐색 중...")

            prevent_sleep(last_mouse_pos, last_mouse_move)
            time.sleep(Settings.SEARCH_INTERVAL)
            
    except KeyboardInterrupt:
        print("\n⏹️ 사용자가 종료했습니다.")
    except Exception as e:
        print(f"\n💥 예상치 못한 오류로 프로그램을 종료합니다: {e}")

if __name__ == "__main__":
    main()