import pyautogui
import time
from pynput import keyboard
import ctypes
import tkinter as tk

# Speed up PyAutoGUI's default delay between actions (default is 0.1)
pyautogui.PAUSE = 0.02

# --- CONFIGURATION ---
pixels_per_4_bars = 193 # REPLACE THIS with your actual pixel measurement
number_of_cuts = 6     # How many times it should cut
pixels_per_track_height = 57 # REPLACE THIS with your actual track height pixel measurement
is_running = False     # Prevents overlapping executions
is_asking_for_input = False # Prevents hotkeys triggering while GUI is open

def get_current_monitor_bounds(x, y):
    # Uses Windows API to get the bounds of the monitor containing the (x, y) point
    try:
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        
        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
                        
        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_ulong),
                        ("rcMonitor", RECT),
                        ("rcWork", RECT),
                        ("dwFlags", ctypes.c_ulong)]
        
        pt = POINT(int(x), int(y))
        hMon = ctypes.windll.user32.MonitorFromPoint(pt, 2) # 2 = MONITOR_DEFAULTTONEAREST
        
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        ctypes.windll.user32.GetMonitorInfoW(hMon, ctypes.byref(mi))
        
        return mi.rcMonitor.left, mi.rcMonitor.right, mi.rcMonitor.top, mi.rcMonitor.bottom
    except Exception:
        # Fallback to PyAutoGUI's default screen size if API fails
        sw, sh = pyautogui.size()
        return 0, sw, 0, sh

def ask_for_bars(x, y):
    global is_asking_for_input
    is_asking_for_input = True
    
    root = tk.Tk()
    root.overrideredirect(True) # Removes title bar for a clean alert box look
    
    # 160x50 window, positioned so (x, y) is perfectly in the center
    win_width, win_height = 160, 50
    pos_x = int(x - win_width / 2)
    pos_y = int(y - win_height / 2)
    
    root.geometry(f"{win_width}x{win_height}+{pos_x}+{pos_y}")
    root.attributes("-topmost", True)
    root.configure(bg='white', highlightbackground='black', highlightthickness=2)
    
    result = [None]
    
    def on_key(event):
        if event.keysym == 'Escape':
            root.quit()
        elif event.char and event.char.isdigit():
            result[0] = int(event.char)
            root.quit()
        return "break" # Prevents further event propagation
        
    label = tk.Label(root, text="Press number of bars...", bg='white', font=("Arial", 10, "bold"))
    label.pack(expand=True, fill='both')

    root.bind('<Key>', on_key)
    
    # Grab all focus to ensure FL Studio receives no background inputs
    root.grab_set()
    root.focus_force()
    
    root.mainloop()
    
    try:
        root.destroy()
    except Exception:
        pass
        
    is_asking_for_input = False
    return result[0]

def perform_cuts(start_x, start_y, selected_bars):
    global is_running
    
    min_x, max_x, min_y, max_y = get_current_monitor_bounds(start_x, start_y)
    actual_cuts = number_of_cuts
    
    # Calculate dynamic pixel distance based on the number of bars selected
    pixels_per_bar = pixels_per_4_bars / 4.0
    segment_width = selected_bars * pixels_per_bar
    
    print("Executing cuts...")
    # Press 'c' to select the Slice tool
    pyautogui.press('c')
    
    # Hold shift for perfectly straight vertical cuts
    pyautogui.keyDown('shift')
    
    for i in range(number_of_cuts):
        # Calculate the X position for the next cut
        cut_x = int(start_x + (i * segment_width))
        
        # Stop if we are about to cut outside the monitor's boundaries
        if cut_x >= max_x or cut_x < min_x:
            print(f"Reached monitor edge at cut {i}. Stopping further cuts.")
            actual_cuts = i
            break
            
        pyautogui.click(x=cut_x, y=start_y)
        time.sleep(0.01)
        
    # Release shift
    pyautogui.keyUp('shift')
    # Press 'p' to return to the Draw/Pencil tool
    pyautogui.press('p')
    time.sleep(0.05)
    
    print("Stacking segments...")
    # Grab offset ensures we click slightly inside the clip, not exactly on the cut line
    grab_offset_x = 10 
    
    for i in range(1, actual_cuts):
        grab_x = int(start_x + (i * segment_width) + grab_offset_x)
        grab_y = start_y
        
        target_x = start_x + grab_offset_x
        target_y = start_y + (i * pixels_per_track_height)
        
        # Stop if the drag target goes outside the monitor
        if grab_x >= max_x or grab_x < min_x or target_y >= max_y or target_y < min_y:
            print(f"Reached monitor edge. Stopping stacking at segment {i}.")
            break

        # Move to segment, click, and drag
        pyautogui.moveTo(grab_x, grab_y)
        time.sleep(0.01)
        pyautogui.mouseDown(button='left')
        time.sleep(0.01)
        pyautogui.moveTo(target_x, target_y, duration=0.05)
        time.sleep(0.01)
        pyautogui.mouseUp(button='left')
        time.sleep(0.01)

    print("Finished!")
    is_running = False

def on_press(key):
    global number_of_cuts, is_running
    
    if is_asking_for_input:
        return
        
    try:
        # Stop the listener gracefully if '1' is pressed
        if key.char == '1':
            print("\n'1' detected. Exiting the script without closing the kernel...")
            return False

        # Trigger only when the '2' key is pressed
        if key.char == '2':
            if is_running:
                return
            is_running = True
            
            x, y = pyautogui.position()
            bars = ask_for_bars(x, y)
            
            if bars is not None and bars > 0:
                # Brief delay to allow the GUI to close and FL Studio to regain keyboard focus
                time.sleep(0.3)
                perform_cuts(x, y, bars)
            else:
                is_running = False
    except AttributeError:
        pass

print("Macro script running in the background...")
print("Press '2' inside FL Studio to execute cuts. Press '1' to stop the script gracefully.")

# Keep the script listening in the background
try:
    with keyboard.Listener(on_press=on_press) as listener:
        listener.join()
except KeyboardInterrupt:
    print("\nCtrl+C detected. Exiting macro script...")