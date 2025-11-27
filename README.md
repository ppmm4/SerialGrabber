# SerialGrabber 
Internal tool for collection of serial numbers from Windows computers. Compatible with both Windows 10 and 11.

***Setup Instructions***
1. Firstly you need to download the latest Python version using your preferred method. 
```cmd
$ pip install requests
```

2. Now you can clone this repository to your IDE/Folder of choice.
```bash
# Clone this repository
$ git clone https://github.com/ppmm4/SerialGrabber

# Go into the repository
$ cd serialgrabber
```

3. Encode your endpoint URL in base 64 and paste it in the code.

```py
$ def get_flow_url():
$    encoded = "YOUR_URL_HERE" 
$    return base64.b64decode(encoded).decode()
```

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;You can do this by simply running this command is Powershell:
```Powershell
$[Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes("YOUR_URL_HERE"))
```
4. Download your preferred Python packager or my recommendation, <a href="https://pypi.org/project/auto-py-to-exe/">auto-py-to-exe</a> so you can then package your .py script into an .exe file and start using it.


5. Deploy it to users

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;You now give the SerialGrabber.exe to users.
User workflow is VERY simple:

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;>Run exe

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;>Program auto-detects machine info

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;>If serial not found → user enters it

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;>User enters name + team number

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;>Press OK

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;>Done

&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;The program stops users from opening 2 copies at once.


_______________________________________________


***Endpoint Setup***
1. You can use whatever method you want, i strongly recommend <a href="https://www.microsoft.com/en/power-platform/products/power-automate?market=af">Microsoft Flows</a> because of how easily it intergrates into a business but the choice is truly yours, this will work with anything. 

2. Payloads have 2 types. Normal and Error. The type is always mentioned, and in my case i used it to condition the logic inside the flow. error payloads go to a different place then succesful runs.
   
Normal:
```json
{
  "payload_type": "Normal",
  "serial_number": "ABC1234XYZ", 
  "name": "John Doe",
  "team_number": "12",

  "bios_serial": "ABC1234XYZ",
  "system_product_serial": "1234-5678-9999",
  "system_enclosure_serial": "SN112233",
  "bios_wmic": "ABC1234XYZ",
  "product_wmic": "1234-5678-9999",
  "motherboard_serial": "MB999111",

  "manual_entry": "Not used",

  "computer_name": "LAPTOP-TEST123",
  "username": "jdoe",
  "domain": "company.local",
  "os_version": "Microsoft Windows 10 Pro",
  "manufacturer": "Dell Inc.",
  "model": "Latitude 5490",
  "collection_timestamp": "2025-02-19 12:34:55"
}
```
Error:
```json
{
  "payload_type": "error",
  "critical_error": "Unexpected error: list index out of range\nTraceback (most recent call last):\n  File \"collector.py\", line 421, in main\n    ...",
  "context": "Main",

  "error_log": "[2025-02-19 13:05:44] Main: Unexpected error: list index out of range",

  "error_timestamp": "2025-02-19 13:05:44",
  "computer_name": "LAPTOP-CRASH123",
  "username": "jdoe"
}
```



