"""Reversible optimizer pause for one verified Windows process handle."""
import ctypes
import ctypes.wintypes as wt
from pathlib import Path


class ProcessPause:
    def __init__(self,pid,expected_name='sekiro.exe'):
        self.kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        self.native=ctypes.WinDLL('ntdll',use_last_error=True)
        self.kernel.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD]
        self.kernel.OpenProcess.restype=wt.HANDLE
        self.kernel.CloseHandle.argtypes=[wt.HANDLE]
        self.kernel.QueryFullProcessImageNameW.argtypes=[wt.HANDLE,wt.DWORD,wt.LPWSTR,ctypes.POINTER(wt.DWORD)]
        for name in ('NtSuspendProcess','NtResumeProcess'):
            function=getattr(self.native,name);function.argtypes=[wt.HANDLE];function.restype=wt.LONG
        self.handle=self.kernel.OpenProcess(0x0800|0x1000,False,pid)
        self.paused=False
        if not self.handle:raise ctypes.WinError(ctypes.get_last_error())
        buffer=ctypes.create_unicode_buffer(32768);length=wt.DWORD(len(buffer))
        if not self.kernel.QueryFullProcessImageNameW(self.handle,0,buffer,ctypes.byref(length)):
            self.kernel.CloseHandle(self.handle);self.handle=None
            raise ctypes.WinError(ctypes.get_last_error())
        if Path(buffer.value).name.casefold()!=expected_name.casefold():
            self.kernel.CloseHandle(self.handle);self.handle=None
            raise RuntimeError('Refusing to pause an unexpected executable')

    def suspend(self):
        if self.paused:return
        status=self.native.NtSuspendProcess(self.handle)
        if status<0:raise RuntimeError(f'Process suspension failed: {status:#x}')
        self.paused=True

    def close(self):
        if not self.handle:return
        if self.paused:
            status=self.native.NtResumeProcess(self.handle)
            if status<0:raise RuntimeError(f'Process resume failed: {status:#x}')
            self.paused=False
        self.kernel.CloseHandle(self.handle);self.handle=None
