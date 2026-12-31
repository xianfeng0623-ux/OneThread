"""Desktop scheduling predicates. No keyboard, mouse or window content is read."""
import ctypes
import time


class LastInput(ctypes.Structure):
    _fields_ = [('size',ctypes.c_uint32), ('tick',ctypes.c_uint32)]


def idle_seconds():
    try:
        data = LastInput(ctypes.sizeof(LastInput), 0)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(data)):
            return ((ctypes.windll.kernel32.GetTickCount() - data.tick) & 0xffffffff) // 1000
    except (OSError, AttributeError):
        pass
    return None


def configure(cfg, data):
    minutes = data.get('idleMinutes')
    if type(minutes) is not int or not 0 <= minutes <= 1440:
        raise ValueError('空闲分钟数应为 0 至 1440 的整数')
    if type(data.get('keepWorking')) is not bool:
        raise ValueError('请指定关窗后的运行方式')
    cfg.update(idleMinutes=minutes, keepWorking=data['keepWorking'])


def waiting(cfg, leases):
    if not cfg.get('keepWorking', True) and not any(
            end > time.monotonic() for end in list(leases.values())):
        return '等待重新打开窗口'
    minutes = cfg.get('idleMinutes', 0)
    if minutes:
        seconds = idle_seconds()
        if seconds is None:
            return '未能读取 Windows 空闲时间，自动探索已等待'
        if seconds < minutes * 60:
            return f'等待电脑连续空闲 {minutes} 分钟'
    return ''


class Windows:
    """Out-of-order poll requests must not revive a window after pagehide."""
    def __init__(self):
        self.last = {}

    def touch(self, leases, sid, op, serial=None):
        now = time.monotonic()
        if type(serial) is int and 0 < serial < 2**53:
            if serial <= self.last.get(sid,(0,0))[0]:
                return
            if len(self.last)>256:
                self.last = {k:v for k,v in self.last.items() if v[1]>now}
            self.last[sid] = (serial,now+180)
        elif sid in self.last:
            return
        if op=='leave':
            leases.pop(sid,None)
        else:
            leases[sid]=now+105
