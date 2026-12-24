"""Read-only Windows local Docker endpoint diagnostics; no Docker CLI or WSL startup.
Only fixed named pipes, service state and process names are queried; no connect or commands.
"""
from __future__ import annotations
import ctypes,os
from ctypes import wintypes as W
from ccs_n8n import digest
OP="ccs.n8n.diagnose_engine"
PIPES={"linux_engine":r"\\.\pipe\dockerDesktopLinuxEngine","default_engine":r"\\.\pipe\docker_engine"}
SERVICES=("com.docker.service","WslService","LxssManager")
PROCESS_NAMES={"docker desktop.exe":"desktop_ui","com.docker.backend.exe":"desktop_backend","wslservice.exe":"wsl_service_host","vmmemwsl":"wsl_vm"}
STATUS={1:"stopped",2:"start_pending",3:"stop_pending",4:"running",5:"continue_pending",6:"pause_pending",7:"paused"}
def _error(code):
    return {2:"not_found",3:"not_found",5:"access_denied",6:"invalid_handle",121:"timeout",231:"busy",1060:"not_installed"}.get(code,"other_error")
def classify(pipes,services,processes):
    linux=pipes.get("linux_engine")
    if linux=="access_denied":return "pinned_linux_pipe_access_denied"
    if linux=="not_found":
        if processes.get("desktop_backend") is False:return "linux_pipe_absent_backend_process_absent"
        if processes.get("desktop_backend") is True:return "linux_pipe_absent_backend_process_present"
        return "linux_pipe_absent_backend_process_unknown"
    if linux in ("available","busy","timeout"):return "pipe_present_or_busy_prior_inspect_not_confirmed"
    return "pinned_linux_pipe_status_unconfirmed"
def windows_probe():
    if os.name!="nt":raise ValueError("Windows only")
    k=ctypes.WinDLL("kernel32",use_last_error=True);a=ctypes.WinDLL("advapi32",use_last_error=True)
    k.WaitNamedPipeW.argtypes=[W.LPCWSTR,W.DWORD];k.WaitNamedPipeW.restype=W.BOOL
    pipes={}
    for label,name in PIPES.items():
        ctypes.set_last_error(0)
        if k.WaitNamedPipeW(name,1):pipes[label]="available"
        else:pipes[label]=_error(ctypes.get_last_error())
    a.OpenSCManagerW.argtypes=[W.LPCWSTR,W.LPCWSTR,W.DWORD];a.OpenSCManagerW.restype=W.HANDLE
    a.OpenServiceW.argtypes=[W.HANDLE,W.LPCWSTR,W.DWORD];a.OpenServiceW.restype=W.HANDLE
    a.CloseServiceHandle.argtypes=[W.HANDLE];a.CloseServiceHandle.restype=W.BOOL
    class SERVICE_STATUS(ctypes.Structure):
        _fields_=[(n,W.DWORD) for n in ("type","state","controls","win32","specific","checkpoint","wait")]
    a.QueryServiceStatus.argtypes=[W.HANDLE,ctypes.POINTER(SERVICE_STATUS)];a.QueryServiceStatus.restype=W.BOOL
    services={}
    mgr=a.OpenSCManagerW(None,None,1)
    if not mgr:
        services={name:_error(ctypes.get_last_error()) for name in SERVICES}
    else:
        try:
            for name in SERVICES:
                svc=a.OpenServiceW(mgr,name,4)
                if not svc:services[name]=_error(ctypes.get_last_error());continue
                try:
                    s=SERVICE_STATUS()
                    services[name]=STATUS.get(s.state,"unknown_state") if a.QueryServiceStatus(svc,ctypes.byref(s)) else _error(ctypes.get_last_error())
                finally:a.CloseServiceHandle(svc)
        finally:a.CloseServiceHandle(mgr)
    class PROCESSENTRY32W(ctypes.Structure):
        _fields_=[("dwSize",W.DWORD),("cntUsage",W.DWORD),("th32ProcessID",W.DWORD),("th32DefaultHeapID",ctypes.c_size_t),("th32ModuleID",W.DWORD),("cntThreads",W.DWORD),("th32ParentProcessID",W.DWORD),("pcPriClassBase",W.LONG),("dwFlags",W.DWORD),("szExeFile",W.WCHAR*260)]
    k.CreateToolhelp32Snapshot.argtypes=[W.DWORD,W.DWORD];k.CreateToolhelp32Snapshot.restype=W.HANDLE
    k.Process32FirstW.argtypes=[W.HANDLE,ctypes.POINTER(PROCESSENTRY32W)];k.Process32FirstW.restype=W.BOOL
    k.Process32NextW.argtypes=k.Process32FirstW.argtypes;k.Process32NextW.restype=W.BOOL
    k.CloseHandle.argtypes=[W.HANDLE];k.CloseHandle.restype=W.BOOL
    snapshot=k.CreateToolhelp32Snapshot(2,0);processes={v:None for v in PROCESS_NAMES.values()}
    if snapshot not in (None,ctypes.c_void_p(-1).value):
        try:
            p=PROCESSENTRY32W();p.dwSize=ctypes.sizeof(p)
            ok=k.Process32FirstW(snapshot,ctypes.byref(p))
            if ok:
                found=set()
                while ok:
                    label=PROCESS_NAMES.get(p.szExeFile.lower())
                    if label:found.add(label)
                    ctypes.set_last_error(0);ok=k.Process32NextW(snapshot,ctypes.byref(p))
                if ctypes.get_last_error()==18:processes={v:v in found for v in PROCESS_NAMES.values()}
        finally:k.CloseHandle(snapshot)
    return pipes,services,processes
def diagnosis(probe=windows_probe):
    try:pipes,services,processes=probe()
    except Exception:
        pipes={};services={};processes={}
    # Only closed categories and fixed keys ever leave the adapter.
    permitted={"available","not_found","access_denied","invalid_handle","timeout","busy","not_installed","other_error","unknown_state",*STATUS.values()}
    pipes={key:value for key,value in pipes.items() if key in PIPES and isinstance(value,str) and value in permitted}
    services={key:value for key,value in services.items() if key in SERVICES and isinstance(value,str) and value in permitted}
    processes={key:value for key,value in processes.items() if key in PROCESS_NAMES.values() and (type(value) is bool or value is None)}
    value={"schema":"newapi.ccs.n8n.windows_engine_diagnostic/1","pinned_host":"dockerDesktopLinuxEngine","pipe_status":pipes,"service_status":services,"process_presence":processes,"finding":classify(pipes,services,processes),"engine_health_confirmed":False,"ready_for_telegram":False,"scope":"read-only named-pipe availability, SCM status, process presence; no connection/engine startup"}
    return {**value,"receipt_sha256":digest(value)}
def session(api=None,probe=windows_probe):
    if api is None:import server as api
    def run(payload,ctx):
        if ctx.cancel.is_set():raise ValueError("cancelled")
        return diagnosis(probe)
    op=api.Operation(OP,"Diagnosticar endpoint Windows Docker existente, somente leitura",api.object_schema({}),run,False,"Win32 WaitNamedPipe/SCM query status/process snapshot; fixed allowlist")
    return api.LocalServer(0,operations=[op],scope=[OP])

