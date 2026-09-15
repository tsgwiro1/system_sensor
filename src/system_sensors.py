#!/usr/bin/env python3

from os import error, path
import os
import sys
import json
import time
import yaml
import signal
import pathlib
import argparse
import threading
import paho.mqtt.client as mqtt

from sensors import * 


mqttClient = None
global poll_interval
devicename = None
settings = {}
external_drives = []

class ProgramKilled(Exception):
    pass

def signal_handler(signum, frame):
    raise ProgramKilled

class Job(threading.Thread):
    def __init__(self, interval, execute, *args, **kwargs):
        threading.Thread.__init__(self)
        self.daemon = False
        self.stopped = threading.Event()
        self.interval = interval
        self.execute = execute
        self.args = args
        self.kwargs = kwargs

    def stop(self):
        self.stopped.set()
        self.join()

    def run(self):
        while not self.stopped.wait(self.interval.total_seconds()):
            self.execute(*self.args, **self.kwargs)



def update_sensors():
    payload = {}
    for sensor, attr in sensors.items():
        # Skip sensors that have been disabled or are missing
        if sensor in external_drives or (settings['sensors'][sensor] is not None and settings['sensors'][sensor] == True):
            payload[sensor] = str(attr['function']())
    mqttClient.publish(
        topic=f'system-sensors/sensor/{devicename}/state',
        payload=json.dumps(payload),
        qos=1,
        retain=False,
    )


def remove_config_message(mqttClient, sensor_type, sensor):
    # An empty retained config deletes the entity in Home Assistant
    mqttClient.publish(
        topic=f'homeassistant/{sensor_type}/{devicename}/{sensor}/config',
        payload='',
        qos=1,
        retain=True,
    )


def send_config_message(mqttClient):

    write_message_to_console('Sending config message to host...')     

    for sensor, attr in sensors.items():
        try:
            # Added check in case sensor is an external drive, which is nested in the config
            if sensor in external_drives or settings['sensors'][sensor]:
                config = {
                    'name': attr['name'],
                    # Fixed entity ID, independent of the name; 'entity_id' overrides the key where they differ
                    'default_entity_id': f'{attr["sensor_type"]}.{devicename}_{attr.get("entity_id", sensor)}',
                    'state_topic': f'system-sensors/sensor/{devicename}/state',
                    'value_template': f'{{{{value_json.{sensor}}}}}',
                    'unique_id': f'{devicename}_sensor_{sensor}',
                    'availability_topic': f'system-sensors/sensor/{devicename}/availability',
                    'device': {
                        'identifiers': [f'{devicename}_sensor'],
                        'name': deviceNameDisplay,
                        'manufacturer': 'Raspberry Pi',
                        'model': get_device_model(),
                        'sw_version': get_script_version(),
                    },
                }
                if 'class' in attr:
                    config['device_class'] = attr['class']
                if 'unit' in attr:
                    config['unit_of_measurement'] = attr['unit']
                if 'state_class' in attr:
                    config['state_class'] = attr['state_class']
                if 'display_precision' in attr:
                    config['suggested_display_precision'] = attr['display_precision']
                if 'icon' in attr:
                    config['icon'] = f'mdi:{attr["icon"]}'
                mqttClient.publish(
                    topic=f'homeassistant/{attr["sensor_type"]}/{devicename}/{sensor}/config',
                    payload=json.dumps(config),
                    qos=1,
                    retain=True,
                )
            else:
                remove_config_message(mqttClient, attr['sensor_type'], sensor)
        except Exception as e:
            write_message_to_console('An error was produced while processing ' + str(sensor) + ' with exception: ' + str(e))
            raise

    for sensor, sensor_type in removed_sensors.items():
        remove_config_message(mqttClient, sensor_type, sensor)

    mqttClient.publish(f'system-sensors/sensor/{devicename}/availability', 'online', retain=True)

def _parser():
    """Generate argument parser"""
    parser = argparse.ArgumentParser()
    parser.add_argument('settings', help='path to the settings file')   
    return parser

def set_defaults(settings):
    global poll_interval
    set_default_timezone(pytz.timezone(settings['timezone']))
    poll_interval = settings['update_interval'] if 'update_interval' in settings else 60
    if 'port' not in settings['mqtt']:
        settings['mqtt']['port'] = 1883
    if 'sensors' not in settings:
        settings['sensors'] = {}
    for sensor in sensors:
        if sensor not in settings['sensors']:
            settings['sensors'][sensor] = True
    if 'external_drives' not in settings['sensors'] or settings['sensors']['external_drives'] is None:
        settings['sensors']['external_drives'] = {}

    # 'settings' argument is local, so needs to be returned to overwrite the one in the main function
    return settings

def check_settings(settings):
    values_to_check = ['mqtt', 'timezone', 'devicename', 'client_id']
    for value in values_to_check:
        if value not in settings:
            write_message_to_console(value + ' not defined in settings.yaml! Please check the documentation')
            sys.exit()
    if 'hostname' not in settings['mqtt']:
        write_message_to_console('hostname not defined in settings.yaml! Please check the documentation')
        sys.exit()
    if 'user' in settings['mqtt'] and 'password' not in settings['mqtt']:
        write_message_to_console('password not defined in settings.yaml! Please check the documentation')
        sys.exit()
    if 'power_status' in settings['sensors'] and rpi_power_disabled:
        write_message_to_console('Unable to import rpi_bad_power library, or is incompatible on host architecture. Power supply info will not be shown.')
        settings['sensors']['power_status'] = False
    if 'power_integer_state' in settings:
        write_message_to_console('power_integer_state is deprecated please remove this option power state is now a binary_sensor!')

def add_drives():
    drives = settings['sensors']['external_drives']
    if drives is not None:
        for drive in drives:
            drive_path = settings['sensors']['external_drives'][drive]
            usage = get_disk_usage(drive_path)
            if usage:
                sensors[f'disk_use_{drive.lower()}'] = external_drive_base(drive, drives[drive])
                sensors[f'disk_free_{drive.lower()}'] = external_drive_free_base(drive, drives[drive])
                # Add drive to list with formatted name, for when checking sensors against settings items
                external_drives.append(f'disk_use_{drive.lower()}')
                external_drives.append(f'disk_free_{drive.lower()}')
            else:
                # Skip drives not found. Could be worth sending "not mounted" as the value if users want to track mount status.
                print(drive + ' is not mounted to host. Check config or host drive mount settings.')

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        write_message_to_console('Connected to broker')
        client.subscribe('hass/status')
        mqttClient.publish(f'system-sensors/sensor/{devicename}/availability', 'online', retain=True)
    elif reason_code in ('Bad user name or password', 'Not authorized'):
        write_message_to_console('Authentication failed.\n Exiting.')
        # Callbacks run in the network thread; sys.exit() would only end that thread
        os.kill(os.getpid(), signal.SIGTERM)
    else:
        write_message_to_console('Connection failed: ' + str(reason_code))

def on_message(client, userdata, message):
    print (f'Message received: {message.payload.decode()}'  )
    if(message.payload.decode() == 'online'):
        send_config_message(client)


if __name__ == '__main__':
    try:
        args = _parser().parse_args()
        settings_file = args.settings
    except:
        write_message_to_console('Attempting to find settings file in same folder as ' + str(__file__))
        default_settings_path = str(pathlib.Path(__file__).parent.resolve()) + '/settings.yaml'
        if path.isfile(default_settings_path):
            write_message_to_console('Settings file found, attempting to continue...')
            settings_file = default_settings_path
        else:
            write_message_to_console('Could not find settings.yaml. Please check the documentation')
            exit()

    with open(settings_file) as f:
        settings = yaml.safe_load(f)

    # Make settings file keys all lowercase
    settings = {k.lower(): v for k,v in settings.items()}
    # Prep settings with defaults if keys missing
    settings = set_defaults(settings)
    # Check for settings that will prevent the script from communicating with MQTT broker or break the script
    check_settings(settings)
    
    add_drives()

    devicename = settings['devicename'].replace(' ', '').lower()
    deviceNameDisplay = settings['devicename']

    mqttClient = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=settings['client_id'])
    mqttClient.on_connect = on_connect                      #attach function to callback
    mqttClient.on_message = on_message
    mqttClient.will_set(f'system-sensors/sensor/{devicename}/availability', 'offline', retain=True)
    if 'user' in settings['mqtt']:
        mqttClient.username_pw_set(
            settings['mqtt']['user'], settings['mqtt']['password']
        )
    
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    while True:
        try:
            mqttClient.connect(settings['mqtt']['hostname'], settings['mqtt']['port'])
            break
        except ConnectionRefusedError:
            # sleep for 2 minutes if broker is unavailable and retry. 
            # Make this value configurable?
            # this feels like a dirty hack. Is there some other way to do this?
            time.sleep(120)
        except OSError:
            # sleep for 10 minutes if broker is not reachable, i.e. network is down 
            # Make this value configurable?
            # this feels like a dirty hack. Is there some other way to do this?
            time.sleep(600)
    try:
        send_config_message(mqttClient)
    except Exception as e:
        write_message_to_console('Error while attempting to send config to MQTT host: ' + str(e))
        exit()
    try:    
        update_sensors()
    except Exception as e:
        write_message_to_console('Error while attempting to perform inital sensor update: ' + str(e))
        exit()

    job = Job(interval=dt.timedelta(seconds=poll_interval), execute=update_sensors)
    job.start()

    mqttClient.loop_start()

    while True:
        try:
            sys.stdout.flush()
            time.sleep(1)
        except ProgramKilled:
            write_message_to_console('Program killed: running cleanup code')
            mqttClient.publish(f'system-sensors/sensor/{devicename}/availability', 'offline', retain=True)
            mqttClient.disconnect()
            mqttClient.loop_stop()
            sys.stdout.flush()
            job.stop()
            break
