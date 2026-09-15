#!/usr/bin/env python3

import re
import time
import pytz
import psutil
import socket
import platform
import subprocess
import datetime as dt
import sys
import glob

# Only needed if using alternate method of obtaining CPU temperature (see commented out code for approach)
#from os import walk

__version__ = "1.0.0"

# Network interfaces of the CM4
LAN_INTERFACE = 'eth0'
WLAN_INTERFACE = 'wlan0'

rpi_power_disabled = True
try:
    from rpi_bad_power import new_under_voltage
    if new_under_voltage() is not None:
        # Only enable if import works and function returns a value
        rpi_power_disabled = False
except ImportError:
    pass


# Get OS information
OS_DATA = {}
with open('/etc/os-release') as f:
    for line in f.readlines():
        row = line.strip().split("=")
        OS_DATA[row[0]] = row[1].strip('"')

UTC = pytz.utc
DEFAULT_TIME_ZONE = None

if not rpi_power_disabled:
    _underVoltage = new_under_voltage()

def set_default_timezone(timezone):
    global DEFAULT_TIME_ZONE
    DEFAULT_TIME_ZONE = timezone

def write_message_to_console(message):
    print(message)
    sys.stdout.flush()

def as_local(dattim: dt.datetime) -> dt.datetime:
    global DEFAULT_TIME_ZONE
    """Convert a UTC datetime object to local time zone."""
    if dattim.tzinfo == DEFAULT_TIME_ZONE:
        return dattim
    if dattim.tzinfo is None:
        dattim = UTC.localize(dattim)

    return dattim.astimezone(DEFAULT_TIME_ZONE)

def utc_from_timestamp(timestamp: float) -> dt.datetime:
    """Return a UTC time from a timestamp."""
    return UTC.localize(dt.datetime.utcfromtimestamp(timestamp))

def get_last_boot():
    return str(as_local(utc_from_timestamp(psutil.boot_time())).isoformat())

def get_last_message():
    return str(as_local(utc_from_timestamp(time.time())).isoformat())

# Temperature method depending on system distro
def get_temp():
    temp = 'Unknown'
    # Utilising psutil for temp reading on ARM arch
    try:
        t = psutil.sensors_temperatures()
        for x in ['cpu-thermal', 'cpu_thermal', 'coretemp', 'soc_thermal']:
            if x in t:
                temp = t[x][0].current
                break
    except Exception as e:
            print('Could not establish CPU temperature reading: ' + str(e))
            raise
    return round(temp, 1)

            # Option to use thermal_zone readings instead of psutil

            # base_dir = '/sys/class/thermal/'
            # zone_dir = ''
            # print('Could not cpu_thermal property. Checking thermal zone for x86 architecture')
            # for root, dir, files in walk(base_dir):
            #     for d in dir:
            #         if 'thermal_zone' in d:
            #             temp_type = str(subprocess.check_output(['cat', base_dir + d + '/type']).decode('UTF-8'))
            #             if 'x86' in temp_type:
            #                 zone_dir = d
            #                 break
            # temp = str(int(subprocess.check_output(['cat', base_dir + zone_dir + '/temp']).decode('UTF-8')) / 1000)


# Replaced with psutil method - does this not work fine?
def get_clock_speed():
    clock_speed = int(psutil.cpu_freq().current)
    return clock_speed

def get_disk_usage(path):
    try:
        disk_percentage = str(psutil.disk_usage(path).percent)
        return disk_percentage
    except Exception as e:
        print('Error while trying to obtain disk usage from ' + str(path) + ' with exception: ' + str(e))
        return None # Changed to return None for handling exception at function call location

def get_disk_free(path):
    try:
        return str(round(psutil.disk_usage(path).free / 1024 ** 3, 1))
    except Exception as e:
        print('Error while trying to obtain free disk space from ' + str(path) + ' with exception: ' + str(e))
        return None

def get_memory_usage():
    return str(psutil.virtual_memory().percent)

def get_load(arg):
    return str(psutil.getloadavg()[arg])

def get_cpu_usage():
    return str(psutil.cpu_percent(interval=None))

def get_swap_usage():
    return str(psutil.swap_memory().percent)

def get_wifi_strength():  # subprocess.check_output(['/proc/net/wireless', 'grep wlan0'])
    wifi_strength_value = subprocess.check_output(
                              [
                                  'bash',
                                  '-c',
                                  f'cat /proc/net/wireless | grep {WLAN_INTERFACE}: | awk \'{{print int($4)}}\'',
                              ]
                          ).decode('utf-8').rstrip()
    if not wifi_strength_value:
        wifi_strength_value = '0'
    return (wifi_strength_value)

def get_fanrpm():
    try:
        # Sucht alle 'name' Dateien in den hwmon-Ordnern
        hwmon_paths = glob.glob('/sys/class/hwmon/hwmon*/name')
        
        for name_path in hwmon_paths:
            with open(name_path, 'r') as f:
                name = f.read().strip()
                
            # Wenn der Treibername passt, lesen wir in diesem Ordner die Drehzahl
            if name in ['emc2305', 'emc2301', 'pwmfan']:
                fan_input_path = name_path.replace('name', 'fan1_input')
                with open(fan_input_path, 'r') as f:
                    return f.read().strip()
                    
        # Wenn die Schleife hier ankommt, wurde kein passender Treiber gefunden            
        write_message_to_console('Error: No supported fan (emc2305, emc2301, pwmfan) found in /sys/class/hwmon/')            
        return '0'
    except Exception as e:
        write_message_to_console('Error reading fan rpm: ' + str(e))
        return '0'

def get_batv():
    value = subprocess.check_output(
                              [
                                  'python3',
                                  '/app/usv_status.py',
                                  'v',
                              ]
                          ).decode('utf-8').rstrip()
    if not value:
        value = '0'
    return (value)

def get_bat():
    value = subprocess.check_output(
                              [
                                  'python3',
                                  '/app/usv_status.py',
                                  'b',
                              ]
                          ).decode('utf-8').rstrip()
    if not value:
        value = '0'
    return (value)

def get_batc():
    value = subprocess.check_output(
                              [
                                  'python3',
                                  '/app/usv_status.py',
                                  'i',
                              ]
                          ).decode('utf-8').rstrip()
    if not value:
        value = '0'
    return (value)

def get_wifi_ssid():
    try:
        ssid = subprocess.check_output(
                                  [
                                      'bash',
                                      '-c',
                                      f'iwgetid {WLAN_INTERFACE} -r',
                                  ]
                              ).decode('utf-8').rstrip()
    except subprocess.CalledProcessError:
        ssid = 'UNKNOWN'
    if not ssid:
        ssid = 'UNKNOWN'
    return (ssid)

def get_rpi_power_status():
    return 'ON' if _underVoltage.get() else 'OFF'

def get_hostname():
    return socket.gethostname()

def get_interface_ip(interface):
    for addr in psutil.net_if_addrs().get(interface, []):
        if addr.family == socket.AF_INET:
            return addr.address
    return None

def get_connection():
    # The default route with the lowest metric carries the traffic
    routes = []
    try:
        with open('/proc/net/route') as f:
            for line in f.readlines()[1:]:
                fields = line.split()
                if fields[1] == '00000000' and int(fields[3], 16) & 1:
                    routes.append((int(fields[6]), fields[0]))
    except OSError as e:
        write_message_to_console('Error reading routing table: ' + str(e))
        return None
    if not routes:
        return None
    interface = min(routes)[1]
    return {LAN_INTERFACE: 'LAN', WLAN_INTERFACE: 'WLAN'}.get(interface, interface)

def get_host_os():
    try:
        return OS_DATA['PRETTY_NAME']
    except:
        return 'Unknown'

def get_host_arch():
    try:
        return platform.machine()
    except:
        return 'Unknown'

def get_script_version():
    return __version__

def get_device_model():
    try:
        with open('/proc/device-tree/model') as f:
            return f.read().strip('\x00\n ')
    except OSError:
        return platform.machine()

# Builds an external drive entry to fix incorrect usage reporting
def external_drive_base(drive, drive_path) -> dict:
    return {
        'name': f'{drive} belegt',
        'unit': '%',
        'icon': 'harddisk',
        'sensor_type': 'sensor',
        'function': lambda: get_disk_usage(f'{drive_path}')
        }

def external_drive_free_base(drive, drive_path) -> dict:
    return {
        'name': f'{drive} frei',
        'class': 'data_size',
        'unit': 'GiB',
        'icon': 'harddisk',
        'sensor_type': 'sensor',
        'function': lambda: get_disk_free(f'{drive_path}')
        }

sensors = {
          'temperature': 
                {'name': 'Temperatur',
                 'class': 'temperature',
                 'unit': '°C',
                 'state_class': 'measurement',
                 'icon': 'thermometer',
                 'sensor_type': 'sensor',
                 'function': get_temp},
          'clock_speed':
                {'name': 'Taktfrequenz',
                 'unit': 'MHz',
                 'sensor_type': 'sensor',
                 'function': get_clock_speed},
          'disk_use':
                {'name': 'Datenträger belegt',
                 'unit': '%',
                 'icon': 'harddisk',
                 'sensor_type': 'sensor',
                 'function': lambda: get_disk_usage('/')},
          'disk_free':
                {'name': 'Datenträger frei',
                 'class': 'data_size',
                 'unit': 'GiB',
                 'icon': 'harddisk',
                 'sensor_type': 'sensor',
                 'function': lambda: get_disk_free('/')},
          'memory_use':
                {'name': 'Arbeitsspeicher',
                 'unit': '%',
                 'icon': 'memory',
                 'sensor_type': 'sensor',
                 'function': get_memory_usage},
          'cpu_usage':
                {'name': 'CPU-Auslastung',
                 'unit': '%',
                 'icon': 'chip',
                 'sensor_type': 'sensor',
                 'function': get_cpu_usage},
          'load_1m':
                {'name': 'Last 1 min',
                 'icon': 'cpu-64-bit',
                 'sensor_type': 'sensor',
                 'function': lambda: get_load(0)},
          'load_5m':
                {'name': 'Last 5 min',
                 'icon': 'cpu-64-bit',
                 'sensor_type': 'sensor',
                 'function': lambda: get_load(1)},
          'load_15m':
                {'name': 'Last 15 min',
                 'icon': 'cpu-64-bit',
                 'sensor_type': 'sensor',
                 'function': lambda: get_load(2)},
          'swap_usage':
                {'name': 'Auslagerungsspeicher',
                 'unit': '%',
                 'icon': 'harddisk',
                 'sensor_type': 'sensor',
                 'function': get_swap_usage},
          'power_status':
                {'name': 'Unterspannung',
                 'entity_id': 'under_voltage',
                 'icon': 'raspberry-pi',
                 'class': 'problem',
                 'sensor_type': 'binary_sensor',
                 'function': get_rpi_power_status},
          'last_boot':
                {'name': 'Letzter Start',
                 'class': 'timestamp',
                 'icon': 'clock',
                 'sensor_type': 'sensor',
                 'function': get_last_boot},
          'hostname':
                {'name': 'Hostname',
                 'icon': 'card-account-details',
                 'sensor_type': 'sensor',
                 'function': get_hostname},
          'ip_lan':
                {'name': 'IP-Adresse LAN',
                 'icon': 'ethernet',
                 'sensor_type': 'sensor',
                 'function': lambda: get_interface_ip(LAN_INTERFACE)},
          'ip_wlan':
                {'name': 'IP-Adresse WLAN',
                 'icon': 'wifi',
                 'sensor_type': 'sensor',
                 'function': lambda: get_interface_ip(WLAN_INTERFACE)},
          'connection':
                {'name': 'Verbindung',
                 'icon': 'lan-connect',
                 'sensor_type': 'sensor',
                 'function': get_connection},
          'host_os':
                {'name': 'Betriebssystem',
                 'icon': 'linux',
                 'sensor_type': 'sensor',
                 'function': get_host_os},
          'host_arch':
                {'name': 'Architektur',
                 'entity_id': 'host_architecture',
                 'icon': 'chip',
                 'sensor_type': 'sensor',
                 'function': get_host_arch},
          'last_message':
                {'name': 'Letzte Meldung',
                 'class': 'timestamp',
                 'icon': 'clock-check',
                 'sensor_type': 'sensor',
                 'function': get_last_message},
          'wifi_strength': 
                {'class': 'signal_strength',
                 'name': 'WLAN-Signal',
                 'unit': 'dBm',
                 'icon': 'wifi',
                 'sensor_type': 'sensor',
                 'function': get_wifi_strength},
          'wifi_ssid': 
                {'name': 'WLAN-Name',
                 'icon': 'wifi',
                 'sensor_type': 'sensor',
                 'function': get_wifi_ssid},
          'fan_rpm':
                {'name': 'Lüfter',
                 'entity_id': 'fan_speed',
                 'icon': 'fan',
                 'unit': 'rpm',
                 'sensor_type': 'sensor',
                 'function': get_fanrpm},
          'bat_v':
                {'name': 'Akkuspannung',
                 'entity_id': 'battery_voltage',
                 'display_precision': 2,
                 'class': 'voltage',
                 'unit': 'V',
                 'sensor_type': 'sensor',
                 'function': get_batv},
          'bat_percent':
                {'name': 'Akku',
                 'entity_id': 'battery',
                 'class': 'battery',
                 'unit': '%',
                 'sensor_type': 'sensor',
                 'function': get_bat},
          'bat_charge_curr':
                {'name': 'Akkustrom',
                 'entity_id': 'battery_current',
                 'class': 'current',
                 'unit': 'mA',
                 'state_class': 'measurement',
                 'sensor_type': 'sensor',
                 'function': get_batc},
          }

# Sensors of earlier versions. Their discovery config is deleted, so Home Assistant removes the entities.
removed_sensors = {
          'net_tx': 'sensor',
          'net_rx': 'sensor',
          'updates': 'sensor',
          'script_version': 'sensor',
          'host_ip': 'sensor',
          }
