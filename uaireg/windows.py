"""Small Windows API boundary: owner-only DACL and current-user DPAPI."""

import ctypes as ct
from ctypes import wintypes as wt

from .types import require

adv = ct.WinDLL("advapi32", use_last_error=True)
kernel = ct.WinDLL("kernel32", use_last_error=True)
crypt = ct.WinDLL("crypt32", use_last_error=True)
ptr = ct.c_void_p
ref = ct.byref


def protect_path(path):
    owner, descriptor, token, dacl, sd = ptr(), ptr(), ptr(), ptr(), ptr()

    def ok(value):
        require(value, "PRIVATE_PATH_REQUIRED", 1)

    try:
        ok(
            not adv.GetNamedSecurityInfoW(
                str(path), 1, 1, ref(owner), None, None, None, ref(descriptor)
            )
        )
        ok(adv.OpenProcessToken(wt.HANDLE(-1), 8, ref(token)))
        size = wt.DWORD()
        adv.GetTokenInformation(token, 1, None, 0, ref(size))
        buf = ct.create_string_buffer(size.value)
        ok(adv.GetTokenInformation(token, 1, buf, size, ref(size)))
        ok(adv.EqualSid(owner, ptr.from_buffer(buf)))
        ok(
            adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(
                "D:P(A;OICI;FA;;;OW)", 1, ref(sd), None
            )
        )
        present, default = wt.BOOL(), wt.BOOL()
        ok(adv.GetSecurityDescriptorDacl(sd, ref(present), ref(dacl), ref(default)))
        ok(present.value and dacl.value)
        ok(not adv.SetNamedSecurityInfoW(str(path), 1, 0x80000004, None, None, dacl, None))
    finally:
        if token:
            kernel.CloseHandle(token)
        if sd:
            kernel.LocalFree(sd)
        if descriptor:
            kernel.LocalFree(descriptor)


class Blob(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("data", ptr)]


def dpapi(value, decrypt=False):
    b = ct.create_string_buffer(value)
    src = Blob(len(value), ct.cast(b, ptr))
    dst = Blob()
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    require(fn(ref(src), None, None, None, None, 1, ref(dst)), "PROTECTION_UNAVAILABLE", 1)
    try:
        return ct.string_at(dst.data, dst.size)
    finally:
        kernel.LocalFree(ptr(dst.data))
