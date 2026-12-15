import os
from netmiko import ConnectHandler
from dotenv import load_dotenv

load_dotenv()

router = {
    "device_type": "cisco_ios",
    "host": "192.168.50.33",
    "username": "jocasta",
    "password": os.environ["ROUTER_PASS"]
}

with ConnectHandler(**router) as conn:
    output = conn.send_command("show ip interface brief")
    print(output)
