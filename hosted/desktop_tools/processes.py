"""Start an installer, wait for it, and stop it the hard way together with everything that it started. Windows only.

A job object holds a process and all its children. Ending the job ends them all at once, and none of them gets a chance to clean up.
"""
import ctypes, subprocess, time
from ctypes import wintypes

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
user = ctypes.WinDLL("user32", use_last_error=True)
kernel.CreateJobObjectW.restype = wintypes.HANDLE
kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
kernel.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
kernel.QueryInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel.CreateFileW.restype = wintypes.HANDLE
kernel.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
SEND = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user.PostMessageW.argtypes = SEND


class ProcessIds(ctypes.Structure):
    _fields_ = [("assigned", wintypes.DWORD), ("count", wintypes.DWORD), ("ids", ctypes.c_size_t * 64)]


class Running:
    """A command, given as one line of text because installers are picky about quotes, and everything that it starts."""

    def __init__(self, command: str, **options):
        self.job = kernel.CreateJobObjectW(None, None)
        self.process = subprocess.Popen(command, **options)
        kernel.AssignProcessToJobObject(self.job, int(self.process._handle))
        self.began = time.perf_counter()

    def ids(self) -> list:
        found = ProcessIds()
        kernel.QueryInformationJobObject(self.job, 3, ctypes.byref(found), ctypes.sizeof(found), None)
        return [found.ids[n] for n in range(found.count)]

    def wait(self, limit: float):
        """The exit code of the process that we started, or None if it is still there."""
        try:
            return self.process.wait(limit)
        except subprocess.TimeoutExpired:
            return None

    def wait_for_all(self, limit: float) -> bool:
        end = time.perf_counter() + limit
        while self.ids() and time.perf_counter() < end:
            time.sleep(0.05)
        return not self.ids()

    def kill_all(self):
        kernel.TerminateJobObject(self.job, 99)
        self.process.wait(30)
        while self.ids():
            time.sleep(0.02)

    def kill_only_the_first(self):
        self.process.kill()
        self.process.wait(30)

    def windows(self) -> list:
        """(handle, class, title, texts inside) of every visible window that these processes have open."""
        ids, found = set(self.ids()), []
        callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def text(window) -> str:
            size = user.SendMessageW(window, 14, 0, 0)                                       # WM_GETTEXTLENGTH
            buffer = ctypes.create_unicode_buffer(size + 1)
            user.SendMessageW(window, 13, size + 1, buffer)                                  # WM_GETTEXT
            return buffer.value

        def each(window, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(window, ctypes.byref(owner))
            if owner.value in ids and user.IsWindowVisible(window):
                name, inside = ctypes.create_unicode_buffer(100), []
                user.GetClassNameW(window, name, 100)

                def child(control, _):
                    if user.IsWindowVisible(control) and text(control).strip():
                        inside.append((control, text(control).strip()))
                    return True

                user.EnumChildWindows(window, callback(child), 0)
                found.append((window, name.value, text(window), inside))
            return True

        user.EnumWindows(callback(each), 0)
        return found

    def seconds(self) -> float:
        return time.perf_counter() - self.began


def run(command: str, limit: float = 120):
    """Run to the end. Gives the exit code, or a description of what is on the screen if there is no end."""
    running = Running(command)
    code = running.wait(limit)
    if code is None:
        shown = "; ".join(f"{title}: {' / '.join(t for _, t in inside)}" for _, _, title, inside in running.windows())
        running.kill_all()
        code = f"no end after {limit:.0f} s, on the screen: {shown or 'nothing'}"
    run.seconds = running.seconds()
    return code if isinstance(code, str) or code < 0x80000000 else hex(code)


class Locked:
    """Hold a file open so that nobody else can open, delete or rename it."""

    def __init__(self, path):
        self.handle = kernel.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)
        if self.handle in (None, ctypes.c_void_p(-1).value):
            raise ctypes.WinError(ctypes.get_last_error())

    def __enter__(self):
        return self

    def __exit__(self, *_):
        kernel.CloseHandle(self.handle)


def press(window, button: int):
    user.PostMessageW(window, 0x0111, button, 0)                                             # WM_COMMAND


def close(window):
    user.PostMessageW(window, 0x0010, 0, 0)                                                  # WM_CLOSE
