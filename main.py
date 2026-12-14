import network
import time
import socket
import json
import select
import sys
from machine import Pin, TouchPad

# Replace NN with the actual team number.
SSID = 'CN-TeamNN'
PASSWORD = 'CNproject123'
# Add registered MAC addresses here, using lowercase colon-separated format.
ALLOWED_MACS = set([
    # 'aa:bb:cc:dd:ee:ff',
])
ALLOW_FILE = 'allowed_macs.json'
LED_PIN = 2
TOUCH_PIN = 4
TOUCH_THRESHOLD = 0.70
RELEASE_THRESHOLD = 0.85
TOUCH_INTERVAL = 100
MAX_CLIENTS = 8
REQUEST_TIMEOUT = 3000
MAX_REQUEST = 5120


def normalize_mac(value):
    value = value.strip().lower().replace('-', ':')
    parts = value.split(':')
    if len(parts) != 6 or any(len(p) != 2 for p in parts):
        raise ValueError('Invalid MAC address')
    if any(c not in '0123456789abcdef' for p in parts for c in p):
        raise ValueError('Invalid MAC address')
    return value


def load_allowlist():
    try:
        with open(ALLOW_FILE) as f:
            entries = json.load(f)
        for entry in entries:
            ALLOWED_MACS.add(normalize_mac(entry))
    except (OSError, ValueError, TypeError) as error:
        print('No usable saved allow-list:', error)


def register_mac(mac):
    # Local serial console only; no HTTP registration endpoint.
    mac = normalize_mac(mac)
    updated = ALLOWED_MACS | {mac}
    with open(ALLOW_FILE, 'w') as f:
        json.dump(sorted(updated), f)
    ALLOWED_MACS.add(mac)
    print('Registered:', mac)


def start_access_point():
    network.WLAN(network.WLAN.IF_STA).active(False)
    ap = network.WLAN(network.WLAN.IF_AP)
    ap.active(True)
    ap.config(ssid=SSID, security=3, key=PASSWORD, max_clients=8)
    ap.ifconfig(('192.168.4.1', '255.255.255.0', '192.168.4.1', '192.168.4.1'))
    print('Wi-Fi:', SSID, '| IP:', ap.ifconfig()[0])
    return ap


def get_connected_clients(ap):
    devices = []
    for station in ap.status('stations'):
        if not station or len(station[0]) != 6:
            continue
        mac = ':'.join('%02x' % b for b in station[0])
        ip = station[1] if len(station) > 1 else None
        if not isinstance(ip, str) or ip == '0.0.0.0':
            ip = None
        devices.append({'mac': mac, 'ip': ip, 'allowed': mac in ALLOWED_MACS})
    return devices


def get_client_mac(ap, ip):
    try:
        matches = [d['mac'] for d in get_connected_clients(ap) if d['ip'] == ip]
        if len(matches) == 1:
            return matches[0]
    except Exception as error:
        print('MAC lookup failed:', error)
    return None  # Fail closed if identification is unavailable or ambiguous.


def calibrate_touch(sensor):
    print('Calibrating: do not touch the wire.')
    total = 0
    for _ in range(20):
        total += sensor.read()
        time.sleep_ms(100)
    baseline = total / 20
    if baseline <= 0:
        raise ValueError('Invalid touch baseline; check GPIO 4')
    print('Touch baseline:', baseline)
    return baseline


def response(status, content, content_type='text/html; charset=utf-8'):
    body = content.encode('utf-8') if isinstance(content, str) else content
    reasons = {200: 'OK', 400: 'Bad Request', 403: 'Forbidden',
               404: 'Not Found', 500: 'Internal Server Error'}
    header = ('HTTP/1.1 %d %s\r\nContent-Type: %s\r\n'
              'Content-Length: %d\r\nCache-Control: no-store\r\n'
              'Connection: close\r\n\r\n') % (status, reasons[status], content_type, len(body))
    return status, header.encode() + body


def json_response(status, data):
    return response(status, json.dumps(data), 'application/json')


def forbidden(path, mac):
    if path.startswith('/api/'):
        return json_response(403, {'error': 'Access denied', 'mac': mac})
    return response(403, '<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">'
                    '<title>403 Forbidden</title><body style="background:#101827;color:white;font-family:Arial;'
                    'text-align:center;padding:35px"><h1>403 Forbidden</h1><p>Device not registered.</p>'
                    '<p>Your MAC address:</p><h2>%s</h2><p>Ask the team to register your device.</p></body>' % (mac or 'Unknown'))


def parse_request(data):
    if len(data) > MAX_REQUEST:
        raise ValueError('Request too large')
    if b'\r\n\r\n' not in data:
        return None
    header, body = data.split(b'\r\n\r\n', 1)
    lines = header.decode().split('\r\n')
    method, path, version = lines[0].split()
    if version not in ('HTTP/1.0', 'HTTP/1.1') or not path.startswith('/'):
        raise ValueError('Invalid request line')
    length = 0
    seen_length = False
    for line in lines[1:]:
        name, value = line.split(':', 1)
        name = name.lower().strip()
        if name == 'transfer-encoding':
            raise ValueError('Unsupported transfer encoding')
        if name == 'content-length':
            if seen_length:
                raise ValueError('Duplicate length')
            seen_length = True
            length = int(value)
    if not 0 <= length <= 1024:
        raise ValueError('Invalid body length')
    if len(body) < length:
        return None
    return method, path, body[:length]


def handle_request(ap, led, touches, method, path, body):
    if method == 'GET' and path == '/':
        with open('index.html', 'rb') as f:
            return response(200, f.read())
    if method == 'GET' and path == '/api/status':
        return json_response(200, {'led': 'on' if led.value() else 'off', 'touches': touches})
    if method == 'POST' and path == '/api/led':
        try:
            data = json.loads(body.decode())
            if not isinstance(data, dict) or data.get('state') not in ('on', 'off'):
                raise ValueError('Invalid state')
            state = data['state']
        except (ValueError, TypeError):
            return json_response(400, {'error': 'Invalid JSON or LED state'})
        led.value(1 if state == 'on' else 0)
        return json_response(200, {'led': state})
    if method == 'GET' and path == '/api/clients':
        return json_response(200, get_connected_clients(ap))
    return json_response(404, {'error': 'Not found'})


def dispatch(ap, led, touches, ip, data):
    # Authenticate even malformed HTTP requests, before returning error codes.
    mac = get_client_mac(ap, ip)
    allowed = mac is not None and mac in ALLOWED_MACS
    path = '(invalid request)'
    try:
        parts = data.split(b'\r\n', 1)[0].split()
        if len(parts) >= 2:
            path = parts[1].decode()
    except Exception:
        pass
    if not allowed:
        result = forbidden(path, mac)
    else:
        try:
            request = parse_request(data)
            if request is None:
                raise ValueError('Incomplete request')
            method, path, body = request
            result = handle_request(ap, led, touches, method, path, body)
        except (ValueError, TypeError):
            result = json_response(400, {'error': 'Invalid request'})
        except Exception as error:
            print('Request error:', error)
            result = json_response(500, {'error': 'Server error'})
    print('ALLOW' if allowed else 'DENY', ip, mac or 'Unknown', path, result[0])
    return result[1]


def start_server(ap, led, sensor, baseline):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('0.0.0.0', 80))
    server.listen(MAX_CLIENTS)
    server.setblocking(False)
    poller = select.poll()
    poller.register(server, select.POLLIN)
    clients = {}
    touches = 0
    held = False
    last_sample = time.ticks_ms()

    def close_client(conn):
        try:
            poller.unregister(conn)
        except Exception:
            pass
        clients.pop(conn, None)
        conn.close()

    print('TCP server on port 80. Ctrl+C to stop for serial registration.')
    try:
        while True:
            now = time.ticks_ms()
            if time.ticks_diff(now, last_sample) >= TOUCH_INTERVAL:
                last_sample = now
                value = sensor.read()
                if not held and value < baseline * TOUCH_THRESHOLD:
                    touches += 1
                    held = True
                    print('Touch detected:', touches)
                elif held and value > baseline * RELEASE_THRESHOLD:
                    held = False
            for event in poller.poll(20):
                conn, flags = event[0], event[1]
                if conn is server:
                    try:
                        new, address = server.accept()
                        if len(clients) >= MAX_CLIENTS:
                            new.close()
                        else:
                            new.setblocking(False)
                            clients[new] = {'ip': address[0], 'data': b'', 'out': None,
                                            'offset': 0, 'start': time.ticks_ms()}
                            poller.register(new, select.POLLIN)
                    except OSError:
                        pass
                    continue
                if conn not in clients:
                    continue
                info = clients[conn]
                try:
                    if info['out'] is None and flags & select.POLLIN:
                        chunk = conn.recv(1024)
                        if not chunk:
                            close_client(conn)
                            continue
                        info['data'] += chunk
                        try:
                            ready = parse_request(info['data']) is not None
                        except (ValueError, TypeError):
                            ready = True
                        if ready:
                            info['out'] = dispatch(ap, led, touches, info['ip'], info['data'])
                            info['data'] = b''
                            poller.modify(conn, select.POLLOUT)
                    elif info['out'] is not None and flags & select.POLLOUT:
                        start = info['offset']
                        sent = conn.send(info['out'][start:start + 1024])
                        if sent:
                            info['offset'] += sent
                        if info['offset'] >= len(info['out']):
                            close_client(conn)
                    elif flags & (select.POLLERR | select.POLLHUP):
                        close_client(conn)
                except OSError as error:
                    # EAGAIN/EWOULDBLOCK: retry on the next poll.
                    if not error.args or error.args[0] not in (11, 35, 10035):
                        close_client(conn)
                except Exception as error:
                    print('Client error:', error)
                    close_client(conn)
            now = time.ticks_ms()
            for conn in list(clients):
                if time.ticks_diff(now, clients[conn]['start']) > REQUEST_TIMEOUT:
                    close_client(conn)
    finally:
        for conn in list(clients):
            close_client(conn)
        server.close()


def main():
    load_allowlist()
    led = Pin(LED_PIN, Pin.OUT)
    led.value(0)
    sensor = TouchPad(Pin(TOUCH_PIN))
    ap = start_access_point()
    baseline = calibrate_touch(sensor)
    start_server(ap, led, sensor, baseline)


if __name__ == '__main__':
    main()
