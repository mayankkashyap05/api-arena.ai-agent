"""Apply and verify the protected Windows token-file DACL using Win32."""

import ctypes as ct
import msvcrt
import re
from ctypes import wintypes as wt


_DACL = 4
_OWNER_AND_DACL = 5
_OWNER_ONLY = "D:P(A;;FA;;;OW)"
_advapi = ct.WinDLL("advapi32", use_last_error=True)
_kernel = ct.WinDLL("kernel32", use_last_error=True)

_advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = (
    wt.LPCWSTR, wt.DWORD, ct.POINTER(wt.LPVOID), ct.POINTER(wt.DWORD)
)
_advapi.SetFileSecurityW.argtypes = (wt.LPCWSTR, wt.DWORD, wt.LPVOID)
_advapi.GetSecurityInfo.argtypes = (
    wt.HANDLE, wt.DWORD, wt.DWORD, wt.LPVOID, wt.LPVOID, wt.LPVOID,
    wt.LPVOID, ct.POINTER(wt.LPVOID)
)
_advapi.GetSecurityInfo.restype = wt.DWORD
_advapi.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = (
    wt.LPVOID, wt.DWORD, wt.DWORD, ct.POINTER(wt.LPWSTR), ct.POINTER(wt.DWORD)
)
_kernel.LocalFree.argtypes = (wt.LPVOID,)
_kernel.LocalFree.restype = wt.LPVOID


def protect(path: str) -> None:
    descriptor = wt.LPVOID()
    if not _advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        _OWNER_ONLY, 1, ct.byref(descriptor), None
    ):
        raise ct.WinError(ct.get_last_error())
    try:
        protected_dacl = _DACL | 0x80000000
        if not _advapi.SetFileSecurityW(path, protected_dacl, descriptor):
            raise ct.WinError(ct.get_last_error())
    finally:
        _kernel.LocalFree(descriptor)


def is_private(fd: int) -> bool:
    descriptor = wt.LPVOID()
    owner = wt.LPVOID()
    status = _advapi.GetSecurityInfo(
        msvcrt.get_osfhandle(fd), 1, _OWNER_AND_DACL, ct.byref(owner), None, None, None,
        ct.byref(descriptor),
    )
    if status:
        raise ct.WinError(status)
    try:
        sddl = wt.LPWSTR()
        if not _advapi.ConvertSecurityDescriptorToStringSecurityDescriptorW(
            descriptor, 1, _OWNER_AND_DACL, ct.byref(sddl), None
        ):
            raise ct.WinError(ct.get_last_error())
        try:
            return _owner_only(sddl.value)
        finally:
            _kernel.LocalFree(ct.cast(sddl, wt.LPVOID))
    finally:
        _kernel.LocalFree(descriptor)


def _owner_only(sddl: str) -> bool:
    # Recognize our Owner Rights ACE and existing protected ACLs that grant
    # access directly to the file owner. Reject all other ACE types and trustees.
    pattern = r"O:([^:()]+)D:P(?:AI)?((?:\(A;;(?:[A-Z]{2}|0x[0-9a-fA-F]+)+;;;[^()]+\))+)"
    match = re.fullmatch(pattern, sddl)
    if not match:
        return False
    owner, entries = match.groups()
    return all(sid in (owner, "OW") for sid in re.findall(r";;;([^()]+)\)", entries))
