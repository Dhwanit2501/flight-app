"""Optional USB knob input. Nonexclusive evdev reader; no key injection.
Only the observed 514c:8850 device/serial is accepted, never a general keyboard.
"""
import asyncio
import os
from pathlib import Path
import struct
import sys

EVENT = struct.Struct('@llHHi')
SERIAL = 'CD70134330393538'

def knob_paths(sysroot=Path('/sys/class/input'), devroot=Path('/dev/input')):
    paths=[]
    for entry in sysroot.glob('event*'):
        device=entry/'device'
        try:
            if (device/'id/vendor').read_text().strip().lower()!='514c': continue
            if (device/'id/product').read_text().strip().lower()!='8850': continue
            if (device/'uniq').read_text().strip()!=SERIAL: continue
            if 'Keyboard' not in (device/'name').read_text(): continue
            paths.append(devroot/entry.name)
        except OSError:
            continue
    return paths

def decode(data):
    """One action per detent key-down; releases/autorepeat don't duplicate it."""
    actions=[]
    for offset in range(0,len(data)-EVENT.size+1,EVENT.size):
        _,_,kind,code,value=EVENT.unpack_from(data,offset)
        if kind==1 and value==1:
            if code==115: actions.append('zoom_in')
            elif code==114: actions.append('zoom_out')
    return actions

def acts_on_knob(app):
    """Only an app that is actually on screen may act on the knob.

    The knob is shared with Pomodoro — its press is reserved for Pomodoro, and
    it is read nonexclusively, so every listener sees the same rotation. Acting
    while hidden made the knob a second launcher for Flight Radar: turning it
    opened the app and zoomed, both in Pomodoro and on an otherwise idle device.
    The physical Up/Down buttons remain Flight Radar's launcher; the knob does
    not launch anything.
    """
    return bool(getattr(app,'visible',False) and getattr(app,'window_enabled',False))

async def knob_loop(app):
    opened={}; warned=set(); tick=0
    try:
        while True:
            if tick%50==0:
                paths=set(knob_paths())
                for path in list(opened):
                    if path not in paths:
                        os.close(opened.pop(path))
                for path in paths-opened.keys():
                    try:
                        opened[path]=os.open(path,os.O_RDONLY|os.O_NONBLOCK)
                        print(f'USB knob connected: {path}',flush=True)
                    except OSError as exc:
                        if path not in warned:
                            print(f'USB knob unavailable: {path}: {exc}',file=sys.stderr,flush=True)
                            warned.add(path)
            for path,fd in list(opened.items()):
                try:
                    data=os.read(fd,EVENT.size*64)
                    if not data: raise OSError('USB knob disconnected')
                    # Never act on an app that is not the one on screen: the
                    # knob is shared with Pomodoro, and acting while hidden
                    # reopened Flight Radar from an idle device.
                    if acts_on_knob(app):
                        for action in decode(data):
                            app.input._emit(action,.35 if action=='near_me' else 0.0)
                except BlockingIOError:
                    pass
                except OSError:
                    os.close(opened.pop(path))
            tick+=1
            await asyncio.sleep(.02)
    finally:
        for fd in opened.values(): os.close(fd)
