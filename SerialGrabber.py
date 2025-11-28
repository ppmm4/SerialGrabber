import os
import subprocess
import requests 
import json
import getpass
import traceback
import tkinter as tk
from tkinter import simpledialog, messagebox
import time
from functools import wraps
import base64
import sys
import ctypes
from typing import Dict, Iterable, Tuple

ERROR_LOG = [] 

def ensure_single_instance():
    # Windows mutex so only 1 instance can run
    mutex_name = "Global\\SerialCollectorMutex"  # global/works across sessions
    handle = ctypes.windll.kernel32.CreateMutexW(None, False, mutex_name)

    # 183 = already running
    if ctypes.windll.kernel32.GetLastError() == 183:
        from tkinter import messagebox, Tk
        root = Tk()
        root.withdraw()
        messagebox.showerror("Already Running", "This application is already open.")
        root.destroy()
        sys.exit(0)

def log_error(error_msg, context=""): # basic error logging
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    full_error = f"[{timestamp}] {context}: {error_msg}"
    ERROR_LOG.append(full_error)
    print(f"ERROR: {full_error}")  

def handle_critical_error(error_msg, context="", show_user=True): # for actual failures
    log_error(error_msg, context)
    if show_user:
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Error", f"An error occurred: {error_msg}")
        root.destroy()
    
    send_error_log(context, error_msg)
    sys.exit(1)

def send_error_log(context, critical_error): # send collected errors
    try:
        if not ERROR_LOG:
            return
            
        error_payload = {
            "payload_type": "error",
            "critical_error": critical_error,
            "context": context,
            "error_log": "\n".join(ERROR_LOG),
            "error_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "computer_name": safe_powershell_query("$env:COMPUTERNAME", "Error Report") or "Unknown",
            "username": safe_powershell_query("$env:USERNAME", "Error Report") or "Unknown"
             }

        try:
            url = get_flow_url()
        except ValueError as exc:
            log_error(str(exc), "Error Report")
            return

        headers = {'Content-Type': 'application/json'}
        response = requests.post(
            url,
            json=error_payload,
            headers=headers,
            timeout=10
        )

    except Exception as e:
        pass  # ignore send fails
       
def get_flow_url():
    encoded = " " # encode your url in base 64 and paste it here.
    return base64.b64decode(encoded).decode()

def validate_serial(serial): # serial checks
    if not serial or not isinstance(serial, str):
        return False
    
    serial = serial.strip()
    
    if len(serial) < 4:
        return False
    
    invalid_serials = [
        'default', 'to be filled by o.e.m.', 'to be filled by oem',
        'not specified', 'n/a',
        '0', '00000000', 'ffffffff', 'unknown', 'null', 'empty', ""
    ]  # you can fill this in with whatever,these are just samples.
    
    if serial.lower() in invalid_serials:
        return False
    
    if len(set(serial.lower())) == 1:
        return False
    
    allowed_chars = set('abcdefghijklmnopqrstuvwxyz0123456789-')
    if not all(c.lower() in allowed_chars for c in serial):
        return False
    
    return True

def safe_powershell_query(cmd, context=""): # run PS quietly
    try:
        result = subprocess.check_output(
            ["powershell", "-NoProfile", "-command", cmd],
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=15
        ).decode().strip()
        
        return result if result else None
        
    except subprocess.TimeoutExpired:
        log_error(f"PowerShell timeout for command: {cmd}", context)
        return None
    except subprocess.CalledProcessError as e:
        log_error(f"PowerShell failed for command '{cmd}': {e}", context)
        return None
    except Exception as e:
        log_error(f"Unexpected error in PowerShell command '{cmd}': {e}", context)
        return None


def run_powershell_batch(commands: Iterable[Tuple[str, str]], context: str = "Batch Query") -> Dict[str, str]:
    # PowerShell script that evaluates each command into a hashtable.
    script_parts = [
        "$ErrorActionPreference='SilentlyContinue';",
        "$props = [ordered]@{}"
    ]

    for label, cmd in commands:
        # avoid breaking the script if the command throws by wrapping in try/catch.
        script_parts.append(
            f"try {{ $props['{label}'] = {cmd} }} catch {{ $props['{label}'] = $null }}"
        )

    script_parts.append("$props | ConvertTo-Json -Depth 4")
    script = "; ".join(script_parts)

    try:
        raw = subprocess.check_output(
            ["powershell", "-NoProfile", "-command", script],
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=20
        ).decode().strip()

        if not raw:
            raise ValueError("Empty PowerShell output")

        return json.loads(raw)

    except subprocess.TimeoutExpired:
        log_error("PowerShell batch timeout", context)
    except json.JSONDecodeError as e:
        log_error(f"PowerShell batch JSON error: {e}", context)
    except Exception as e:
        log_error(f"PowerShell batch failed: {e}", context)

    return {}

def get_all_serials(): # grab all serial sources

    all_serials = {}

    serial_sources = [
        ("bios_serial", "(Get-CimInstance Win32_BIOS).SerialNumber"),
        ("system_product_serial", "(Get-CimInstance Win32_ComputerSystemProduct).IdentifyingNumber"),
        ("system_enclosure_serial", "(Get-CimInstance Win32_SystemEnclosure).SerialNumber"),
        ("bios_wmic", "wmic bios get serialnumber /format:value | findstr SerialNumber="),
        ("product_wmic", "wmic csproduct get identifyingnumber /format:value | findstr IdentifyingNumber="),
        ("motherboard_serial", "(Get-CimInstance Win32_BaseBoard).SerialNumber")
    ]   # you can add more commands here and declare them in the code.

    batch_results = run_powershell_batch(serial_sources, "Serial Detection Batch")

    for label, cmd in serial_sources:
        result = batch_results.get(label)

        # some WMIC outputs include "key=value" so normalize them here.
        if isinstance(result, str) and "=" in result:
            result = result.split("=", 1)[1].strip()

        if result:
            all_serials[label] = result
        else:
            # fallback to single-query path if the batch missed this field.
            single_result = safe_powershell_query(cmd, f"Serial Detection - {label}") if not batch_results else None

            if single_result and "=" in single_result:
                single_result = single_result.split("=", 1)[1].strip()

            all_serials[label] = single_result if single_result else "Not found"

    return all_serials
    
def get_serial_number(all_serials): # this gives priority to the best output.
    priority_order = ["bios_serial", "system_product_serial", "system_enclosure_serial", 
                     "bios_wmic", "product_wmic", "motherboard_serial"]
    
    for source in priority_order:
        if source in all_serials and validate_serial(all_serials[source]):
            return all_serials[source]
    
    return None

def safe_user_input(title, prompt, required=True): # user dialog
    try:
        while True:
            root = tk.Tk()
            root.withdraw()

            value = simpledialog.askstring(title, prompt)
            root.destroy()

            # if user cancels or closes window
            if value is None:
                confirm = messagebox.askyesno(
                    "Exit",
                    "Are you sure you want to quit the program?"
                )
                if confirm:
                    sys.exit(0) 
                else:
                    continue 

            value = value.strip()

            # required but empty
            if required and not value:
                messagebox.showwarning(
                    "Missing Information",
                    f"{prompt} is required."
                )
                continue 

            return value

    except Exception as e:
        log_error(f"Error getting user input for '{prompt}': {e}", "User Input")
        sys.exit(0)


def send_data_with_retry(payload, max_attempts=3): # retry send logic
    try:
        url = get_flow_url()
    except ValueError as exc:
        log_error(str(exc), "Data Send")
        return False

    for attempt in range(max_attempts):
        try:
            headers = {
                'Content-Type': 'application/json',
                'User-Agent': 'SerialCollector/1.0'
            }
            
            response = requests.post(
                url, 
                json=payload, 
                headers=headers,
                timeout=15
            )
            
            if response.status_code in (200, 202):
                return True  # ok
            
            # failed send
            if attempt == max_attempts - 1:
                log_error(f"http fail: {response.status_code}", "Data Send")
                return False
            else:
                time.sleep(2)
                    
        except requests.exceptions.Timeout:
            if attempt == max_attempts - 1:
                log_error("timeout sending", "Data Send")
                return False
            time.sleep(2)
                
        except requests.exceptions.ConnectionError:
            if attempt == max_attempts - 1:
                log_error("connection fail", "Data Send")
                return False
            time.sleep(2)
                
        except Exception as e:
            if attempt == max_attempts - 1:
                log_error("unexpected send error", "Data Send")
                return False
            time.sleep(2)
    
    return False


 
def show_progress_window(message="Collecting system information..."): #progress ui
    progress_root = tk.Tk()
    progress_root.title("Serial Number Collector")
    progress_root.geometry("350x120")
    progress_root.resizable(False, False)

    progress_root.eval('tk::PlaceWindow . center')

    progress_root.attributes('-topmost', True)
    
    main_label = tk.Label(
        progress_root, 
        text=message, 
        font=("Arial", 12, "bold"),
        fg="blue"
    )
    main_label.pack(pady=20)

    status_label = tk.Label(
        progress_root, 
        text="Please wait...", 
        font=("Arial", 10),
        fg="gray"
    )
    status_label.pack(pady=10)

    dots_label = tk.Label(
        progress_root, 
        text="●●●", 
        font=("Arial", 16),
        fg="green"
    )
    dots_label.pack(pady=5)

    progress_root.update()

    return progress_root, status_label

def update_progress_window(progress_root, status_label, new_message):
    try:
        if progress_root and progress_root.winfo_exists():
            status_label.config(text=new_message)
            progress_root.update()
    except:
        pass 

def close_progress_window(progress_root):
    try:
        if progress_root and progress_root.winfo_exists():
            progress_root.destroy()
    except:
        pass  


def get_system_info(): # basic system details

    info = {}

    system_queries = [
        ("computer_name", "$env:COMPUTERNAME"),
        ("username", "$env:USERNAME"),
        ("domain", "$env:USERDNSDOMAIN"),
        ("os_version", "(Get-CimInstance Win32_OperatingSystem).Caption"),
        ("manufacturer", "(Get-CimInstance Win32_ComputerSystem).Manufacturer"),
        ("model", "(Get-CimInstance Win32_ComputerSystem).Model"),
        ("total_memory", "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"),
        ("timestamp", "Get-Date -Format 'yyyy-MM-dd HH:mm:ss'")
    ]

    batch_results = run_powershell_batch(system_queries, "System Info Batch")

    for label, cmd in system_queries:
        result = batch_results.get(label)

        if result:
            info[label] = result
        else:
            # Only do the slower fallback when the batch provides nothing so the
            # common case stays fast.
            single_result = safe_powershell_query(cmd, f"System Info - {label}") if not batch_results else None
            info[label] = single_result if single_result else "Not detected"

    return info

def main():
    progress_window = None
    
    try:   # startup ui
        progress_window, status_label = show_progress_window("Starting detection...")
        
        update_progress_window(progress_window, status_label, "Collecting system information...")
        all_serials = get_all_serials()
        system_info = get_system_info()
        
        update_progress_window(progress_window, status_label, "Processing serial numbers...")
        serial = get_serial_number(all_serials)
        
        close_progress_window(progress_window)
        progress_window = None
        
        if not serial:
            while True:
                manual_serial = safe_user_input("Serial Number", 
                    "Could not detect serial automatically. Please enter the serial number from under your laptop:")
                
                if validate_serial(manual_serial):
                    serial = manual_serial
                    all_serials["manual_entry"] = manual_serial
                    break
                else:
                    root = tk.Tk(); root.withdraw()
                    messagebox.showerror("Invalid Serial", 
                        "The serial number appears to be invalid. Please check and try again.")
                    root.destroy()
        
        # user input
        name = safe_user_input("Your Name", "Enter your full name or email:")
        team_number = safe_user_input("Team Number", "Enter your team number:")
        
        progress_window, status_label = show_progress_window("Sending data...")
        
        payload = {
            "payload_type": "Normal",
            "serial_number": serial,
            "name": name,
            "team_number": team_number,
            "bios_serial": all_serials.get("bios_serial", "Not found"),
            "system_product_serial": all_serials.get("system_product_serial", "Not found"),
            "system_enclosure_serial": all_serials.get("system_enclosure_serial", "Not found"),
            "bios_wmic": all_serials.get("bios_wmic", "Not found"),
            "product_wmic": all_serials.get("product_wmic", "Not found"),
            "motherboard_serial": all_serials.get("motherboard_serial", "Not found"),
            "manual_entry": all_serials.get("manual_entry", "Not used"),
            "computer_name": system_info.get("computer_name", "Unknown"),
            "username": system_info.get("username", "Unknown"),
            "domain": system_info.get("domain", "Unknown"),
            "os_version": system_info.get("os_version", "Unknown"),
            "manufacturer": system_info.get("manufacturer", "Unknown"),
            "model": system_info.get("model", "Unknown"),
            "collection_timestamp": system_info.get("timestamp", "Unknown")
        }
        
        success = send_data_with_retry(payload)
        
        close_progress_window(progress_window)
        progress_window = None
        
        if success:
            root = tk.Tk(); root.withdraw()
            messagebox.showinfo("Success", "Information sent successfully!")
            root.destroy()
        else:
            handle_critical_error("Failed to send data to server", "Data Transmission")
            
    except KeyboardInterrupt:
        log_error("User cancelled operation", "Main Process")
        close_progress_window(progress_window)
        sys.exit(0)
        
    except Exception as e:
        close_progress_window(progress_window)
        error_msg = f"Unexpected error: {e}\n{traceback.format_exc()}"
        handle_critical_error(error_msg, "Main Process")
        
if __name__ == "__main__":
    ensure_single_instance()
    main()
  
