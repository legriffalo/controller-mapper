
import json
from inputs import get_gamepad, devices
import keyboard
import math
import threading
import time
from pynput.keyboard import Key, Controller as KeyboardController
from pynput.mouse import Button, Controller as MouseController
import subprocess
import os
import time
import math
import sys
import pydirectinput
pydirectinput.FAILSAFE = False



profile = {
    
"control_mapping": {
    # Joysticks: [Negative Direction, Positive Direction]
    "LeftJoystickY": ["s", "w"],   # Up, Down
    "LeftJoystickX": ["a", "d"],   # Left, Right
    
    # Mouse Movement Placeholders
    "RightJoystickY": "MOUSE_Y",
    "RightJoystickX": "MOUSE_X",
    
    # Triggers & Bumpers
    "LeftTrigger": "right_click",    # Aim / Secondary
    "RightTrigger": "left_click",    # Fire / Primary
    "LeftBumper": "shift",        # Sprint
    "RightBumper": "q",             # Abilityaddwdwaaasswwdwdwdwadwdwdwadw
    
    # Face Buttons
    "A": "space",                   # Jump
    "B": "c",                       # Crouch
    "X": "r",                       # Reload
    "Y": "e",                       # Interact
    
    # Utilities
    "LeftThumb": "ctrl",          # Prone
    "RightThumb": "v",              # Melee
    "Back": "tab",                # Scoreboard
    "Start": "esc",               # Menu
    
    # D-Pad (Digital)
    "DPadY": ["1","2"],
    "DPadX": ["3","4"],

},
"invert-y":False,
"deadzone1": 0.2,
"deadzone2":0.15, 
"sensitivity":8
}

class ControllerManager:
    #This should work for all standard installs - could the cli get packaged with python app?
    def __init__(self):
        # Path to the HidHide CLI (Standard install path)
        self.cli = r"C:\Program Files\Nefarius Software Solutions\HidHide\x64\HidHideCLI.exe"
   
    def hide_controller(self):
    # Use the EXACT path that worked in your terminal
        python_exe = sys.executable

        try:
            # 1. Add Python to the whitelist (the VIP list)
            subprocess.run(f'"{self.cli}" --app-add "{python_exe}"', shell=True, check=True)
            
            # 2. Enable the cloak
            subprocess.run(f'"{self.cli}" --cloak-on', shell=True, check=True)
            
            print("Controller successfully hidden from other apps!")
        except subprocess.CalledProcessError as e:
            print(f"Failed to hide controller. Are you running Python as Admin? Error: {e}")
            

    def show_controller(self):
        """Restore visibility when script closes"""
        print("controller visibility restored")
        subprocess.run([self.cli, "--cloak-off"])
                   
class XboxController(object):
    # this will change based on whast controller hardware output names are   
    INPUT_MAP = {
        'ABS_Y': ('LeftJoystickY', 1),
        'ABS_X': ('LeftJoystickX', 1),
        'ABS_RY': ('RightJoystickY', 1),
        'ABS_RX': ('RightJoystickX', 1),
        'ABS_Z': ('LeftTrigger', 2),
        'ABS_RZ': ('RightTrigger', 2),
        'BTN_TL': ('LeftBumper', 0),
        'BTN_TR': ('RightBumper', 0),
        'BTN_SOUTH': ('A', 0),
        'BTN_NORTH': ('Y', 0),
        'BTN_WEST': ('X', 0),
        'BTN_EAST': ('B', 0),
        'BTN_THUMBL': ('LeftThumb', 0),
        'BTN_THUMBR': ('RightThumb', 0),
        'BTN_SELECT': ('Start', 0),
        'BTN_START': ('Back', 0),
        'ABS_HAT0Y': ('DPadY', 3),
        'ABS_HAT0X': ('DPadX', 3),
    }

    def __init__(self, debug):
        self.MAX_TRIG_VAL = math.pow(2, 8)   # 256.0
        self.MAX_JOY_VAL = math.pow(2, 15)   # 32768.0
        self.MAX_D_VAL = 1
        self.keyboard = KeyboardController()
        self.mouse = MouseController()
        self.mapping = profile["control_mapping"]
        self.sensitivity = profile["sensitivity"]
        self.invert = profile["invert-y"]
        self.deadzone1 = profile["deadzone1"]
        self.active_keys = set()
        self.lock = threading.Lock()
        self.running = True
        self.sample_rate = 0.01
        self.debug = debug
        self.state = {
            "LeftJoystickY": 0,
            "LeftJoystickX": 0,
            "RightJoystickY": 0,
            "RightJoystickX": 0,
            "LeftTrigger": 0,
            "RightTrigger": 0,
            "LeftBumper": 0,
            "RightBumper": 0,
            "A": 0,
            "X": 0,
            "Y": 0,
            "B": 0,
            "LeftThumb": 0,
            "RightThumb": 0,
            "Back": 0,
            "Start": 0,
            "DPadY": 0,
            "DPadX": 0,
        }
        self.special_keys = {
            # Keyboard Specials
            "shift": Key.shift,
            "shift_r": Key.shift_r,
            "ctrl": Key.ctrl,
            "ctrl_r": Key.ctrl_r,
            "alt": Key.alt,
            "alt_gr": Key.alt_gr,
            "enter": Key.enter,
            "esc": Key.esc,
            "space": Key.space,
            "tab": Key.tab,
            "backspace": Key.backspace,
            "caps_lock": Key.caps_lock,
            "f1": Key.f1, "f2": Key.f2, "f3": Key.f3, "f4": Key.f4,
            "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
            "home": Key.home, "end": Key.end, "page_up": Key.page_up, "page_down": Key.page_down,
            
            # Mouse Specials
            "left_click": Button.left,
            "right_click": Button.right,
            "middle_click": Button.middle
        }
    
        self._monitor_thread = threading.Thread(target=self._monitor_controller, args=())
        self._monitor_thread.daemon = True
        self._monitor_thread.start()
        
        self._output_thread = threading.Thread(target =self._output_to_keyboard, args =())
        self._output_thread.daemon = True
        self._output_thread.start()

    def read(self): # return the buttons/triggers that you care about in this methode
        return self.state
            

    def get_input_value(self, key_name):
            """
            Returns the pynput Key/Button object if required, 
            otherwise returns the string itself.
            """
            if not key_name:
                return None
                
            clean_name = key_name.lower().strip()
            
            # Return the pynput object if it's in our special list, 
            # otherwise return the original string (e.g., "a", "w", "1")
            return self.special_keys.get(clean_name, key_name)
        
    def _output_to_keyboard(self):
        while self.running:
            with self.lock:
                copy_state = self.state.copy()
                raw_x = self.state["RightJoystickX"]
                raw_y = self.state["RightJoystickY"]
                
            magnitude = (raw_x**2 + raw_y**2)**0.5

            if magnitude > 0.1:
                # If magnitude is > 1 (corners), normalize it to 1.0 
                # This ensures diagonal isn't faster than straight
                if magnitude > 1.0:
                    norm_x = raw_x / magnitude
                    norm_y = raw_y / magnitude
                else:
                    norm_x = raw_x
                    norm_y = raw_y

                # 3. Apply Scaling and Inversion
                # but the vector direction is now correct.
                invert = -1 if self.invert else 1
                
                move_x = int(norm_x * self.sensitivity)
                move_y = int(norm_y * -self.sensitivity * invert)
                # Inside your loop where you handle MOUSE_X/Y
                # Disable pydirectinput's safety pause (makes it faster)
                pydirectinput.PAUSE = 0 
    
                pydirectinput.moveRel(move_x, move_y, relative=True)                
                # self.mouse.move(move_x, move_y)
                
            for hardware_key, target in self.mapping.items():
                if isinstance(target, str):
                    target = self.get_input_value(target)
                
                if target == 0: 
                    continue
                
                val = copy_state[hardware_key]
                if target in ["MOUSE_X", "MOUSE_Y"]:
                    continue 
                # # 1. Handle Mouse Movement
                # if target == "MOUSE_X":
                #     if abs(val) > 0.1:
                #         self.mouse.move(int(val * 15), 0)
                # elif target == "MOUSE_Y":
                #     if abs(val) > 0.1:
                #         invert = -1 if self.invert else 1
                #         # Negative val is Up on Stick, but move(0, -15) is Up on Mouse
                #         self.mouse.move(0, invert*int(val * -15))

                # 2. Handle Joystick -> Keyboard (Lists)
                elif isinstance(target, list):
                    neg_key, pos_key = target
                    self._update_input(neg_key, val < -self.deadzone1)
                    self._update_input(pos_key, val > self.deadzone1)

                # 3. Handle Buttons (Strings, Keys, or Mouse Buttons)
                else:
                    self._update_input(target, val > 0.5)

            time.sleep(self.sample_rate)
     
             
    def _update_input(self, target, should_be_down):
        """
        Handles holding keys/buttons. 
        'should_be_down' is the boolean (e.g., val > 0.5)
        """
        # 1. Determine if we are talking to Mouse or Keyboard
        is_mouse_button = isinstance(target, Button)
        device = self.mouse if is_mouse_button else self.keyboard
        
        if should_be_down:
            if self.debug: print(f"HOLDING: {target}")
            # Only send 'press' if the key isn't already in our 'held' set
            if target not in self.active_keys:
                device.press(target)
                self.active_keys.add(target)
                if self.debug: print(f"typing: {target}")
        else:
            # Only send 'release' if we are currently holding it
            if target in self.active_keys:
                device.release(target)
                self.active_keys.remove(target)
                if self.debug: print(f"RELEASED: {target}")  
                       
    def _monitor_controller(self):
        while self.running:
            # time.sleep(self.sample_rate) 
            events = get_gamepad()
            with self.lock:
                for event in events:
                    # print(event.code)
                    # Check if this hardware code is one we care about
                    if event.code in self.INPUT_MAP:
                        state_key, scale_type = self.INPUT_MAP[event.code]
                        
                        # Apply the correct math based on the scale_type
                        if scale_type == 1: # Joystick
                            self.state[state_key] = event.state / self.MAX_JOY_VAL
                        elif scale_type == 2: # Trigger
                            self.state[state_key] = event.state / self.MAX_TRIG_VAL
                        elif scale_type == 3: # d-pad
                            self.state[state_key] = event.state / self.MAX_D_VAL
                        else: # Raw Digital (0 or 1)
                            self.state[state_key] = event.state
            # if self.debug:
            #     print(self.state)
                
            time.sleep(self.sample_rate)
                            
                                 
if __name__ == '__main__':
    cloak = ControllerManager()
    cloak.hide_controller()
    joy = XboxController(debug=True)
    
    # Keep the main thread alive so the daemon threads can work
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        cloak.show_controller()
        print("Closing...")
        joy.running = False
        
    cloak.show_controller()

