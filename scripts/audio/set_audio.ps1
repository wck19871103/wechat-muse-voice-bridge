# set_audio.ps1 v2 - endpoint discovery via registry (MMDevices), default
# reporting via IMMDeviceEnumerator, default switching via IPolicyConfig.
# Usage:
#   powershell -STA -File set_audio.ps1 list
#   powershell -STA -File set_audio.ps1 set "CABLE Input" render
#   powershell -STA -File set_audio.ps1 set "CABLE Output" capture
param([string]$Action = 'list', [string]$Fragment = '', [string]$Flow = '')

$code = @'
using System;
using System.Runtime.InteropServices;

public enum EDataFlow2 { eRender = 0, eCapture = 1, eAll = 2 }
public enum ERole2 { eConsole = 0, eMultimedia = 1, eCommunications = 2 }

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
public class MMDeviceEnumeratorComObject2 { }

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("A95664D2-9614-4F35-A746-DE8DB63617E6")]
public interface IMMDeviceEnumerator2 {
    int EnumAudioEndpoints(EDataFlow2 dataFlow, int dwStateMask, out IntPtr ppDevices);
    int GetDefaultAudioEndpoint(EDataFlow2 dataFlow, ERole2 role, out IMMDevice2 ppEndpoint);
    int GetDevice(string pwstrId, out IMMDevice2 ppDevice);
    int RegisterEndpointNotificationCallback(IntPtr pClient);
    int UnregisterEndpointNotificationCallback(IntPtr pClient);
}

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("D666063F-1587-4E43-81F1-B948E807363F")]
public interface IMMDevice2 {
    int Activate(ref Guid iid, int dwClsCtx, IntPtr pActivationParams, [MarshalAs(UnmanagedType.IUnknown)] out object ppInterface);
    int OpenPropertyStore(int stgmAccess, out IntPtr ppProperties);
    int GetId([MarshalAs(UnmanagedType.LPWStr)] out string ppstrId);
    int GetState(out int pdwState);
}

[ComImport, Guid("870AF99C-171D-4F9E-AF0D-E63DF40C2BC9")]
public class PolicyConfigClient2 { }

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("F8679F50-850A-41CF-9C72-430F290290C8")]
public interface IPolicyConfig2 {
    int GetMixFormat(string pszDeviceName, IntPtr ppFormat);
    int GetDeviceFormat(string pszDeviceName, int bDefault, IntPtr ppFormat);
    int ResetDeviceFormat(string pszDeviceName);
    int SetDeviceFormat(string pszDeviceName, IntPtr pEndpointFormat, IntPtr MixFormat);
    int GetProcessingPeriod(string pszDeviceName, int bDefault, IntPtr pmftDefaultPeriod, IntPtr pmftMinimumPeriod);
    int SetProcessingPeriod(string pszDeviceName, IntPtr pmftPeriod);
    int GetShareMode(string pszDeviceName, IntPtr pMode);
    int SetShareMode(string pszDeviceName, IntPtr mode);
    int GetPropertyValue(string pszDeviceName, IntPtr key, out IntPtr pv);
    int SetPropertyValue(string pszDeviceName, IntPtr key, ref IntPtr pv);
    int SetDefaultEndpoint([MarshalAs(UnmanagedType.LPWStr)] string pszDeviceName, ERole2 role);
    int SetEndpointVisibility(string pszDeviceName, int bVisible);
}

public static class AudioUtil2 {
    public static string DefaultId(EDataFlow2 flow) {
        var en = (IMMDeviceEnumerator2)(new MMDeviceEnumeratorComObject2());
        IMMDevice2 dev; int hr = en.GetDefaultAudioEndpoint(flow, ERole2.eConsole, out dev);
        if (hr != 0 || dev == null) return "ERR:" + hr;
        string id; dev.GetId(out id); return id;
    }
    public static void SetDefault(string endpointId) {
        var pc = (IPolicyConfig2)(new PolicyConfigClient2());
        pc.SetDefaultEndpoint(endpointId, ERole2.eConsole);
        pc.SetDefaultEndpoint(endpointId, ERole2.eMultimedia);
        pc.SetDefaultEndpoint(endpointId, ERole2.eCommunications);
    }
}
'@

Add-Type -TypeDefinition $code -Language CSharp

function Get-Endpoints([string]$Kind) {
    # $Kind: Render or Capture
    $base = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\$Kind"
    $prefix = if ($Kind -eq 'Render') { '{0.0.0.00000000}.' } else { '{0.0.1.00000000}.' }
    Get-ChildItem $base -ErrorAction SilentlyContinue | ForEach-Object {
        $props = Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue
        $nameProp = Get-ItemProperty ($_.PSPath + '\Properties') -ErrorAction SilentlyContinue
        $fname = $nameProp.'{a45c254e-df1c-4efd-8020-67d146a850e0},14'
        if ($fname -and $props.DeviceState -eq 1) {
            [PSCustomObject]@{ Name = $fname; Id = $prefix + $_.PSChildName }
        }
    }
}

if ($Action -eq 'list') {
    foreach ($kind in 'Render','Capture') {
        $flow = if ($kind -eq 'Render') { [EDataFlow2]::eRender } else { [EDataFlow2]::eCapture }
        $defId = [AudioUtil2]::DefaultId($flow)
        "--- $kind (default: $defId) ---"
        Get-Endpoints $kind | ForEach-Object {
            $mark = if ($_.Id -eq $defId) { '*DEFAULT* ' } else { '' }
            "$mark$($_.Name) || $($_.Id)"
        }
    }
} elseif ($Action -eq 'setid') {
    [AudioUtil2]::SetDefault($Fragment)
    "SETID -> $Fragment"
} elseif ($Action -eq 'set') {
    $kind = if ($Flow -eq 'render') { 'Render' } else { 'Capture' }
    $hit = Get-Endpoints $kind | Where-Object { $_.Name -like "*$Fragment*" } | Select-Object -First 1
    if ($hit) {
        [AudioUtil2]::SetDefault($hit.Id)
        "SET $kind -> $($hit.Name)"
    } else {
        "NOT FOUND: $Fragment in $kind"
    }
}
