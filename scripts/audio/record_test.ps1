# record_test.ps1 - record N seconds from the DEFAULT capture endpoint to a 16-bit mono WAV
# while optionally playing a wav on the default render endpoint; report peak amplitude.
# Usage: powershell -STA -File record_test.ps1 [seconds] [playwav] [recout.wav] [outfile]
param([int]$Seconds = 30, [string]$Wav = '', [string]$RecOut = 'C:\path\to\workdir\call_record.wav', [string]$Out = 'C:\path\to\workdir\record_result.txt')

$code = @'
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

public enum EDataFlow4 { eRender = 0, eCapture = 1 }
public enum ERole4 { eConsole = 0, eMultimedia = 1, eCommunications = 2 }

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
public class MMDeviceEnumeratorComObject4 { }

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("A95664D2-9614-4F35-A746-DE8DB63617E6")]
public interface IMMDeviceEnumerator4 {
    int EnumAudioEndpoints(EDataFlow4 dataFlow, int dwStateMask, out IntPtr ppDevices);
    int GetDefaultAudioEndpoint(EDataFlow4 dataFlow, ERole4 role, out IMMDevice4 ppEndpoint);
    int GetDevice(string pwstrId, out IMMDevice4 ppDevice);
    int RegisterEndpointNotificationCallback(IntPtr pClient);
    int UnregisterEndpointNotificationCallback(IntPtr pClient);
}

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("D666063F-1587-4E43-81F1-B948E807363F")]
public interface IMMDevice4 {
    int Activate(ref Guid iid, int dwClsCtx, IntPtr pActivationParams, [MarshalAs(UnmanagedType.IUnknown)] out object ppInterface);
    int OpenPropertyStore(int stgmAccess, out IntPtr ppProperties);
    int GetId([MarshalAs(UnmanagedType.LPWStr)] out string ppstrId);
    int GetState(out int pdwState);
}

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2")]
public interface IAudioClient4 {
    int Initialize(int shareMode, int streamFlags, long hnsBufferDuration, long hnsPeriodicity, IntPtr pFormat, IntPtr audioSessionGuid);
    int GetBufferSize(out uint pNumBufferFrames);
    int GetStreamLatency(out long pStreamLatency);
    int GetCurrentPadding(out uint pNumPaddingFrames);
    int IsFormatSupported(int shareMode, IntPtr pFormat, out IntPtr ppClosestMatch);
    int GetMixFormat(out IntPtr ppDeviceFormat);
    int GetDevicePeriod(out long phnsDefaultDevicePeriod, out long phnsMinimumDevicePeriod);
    int Start();
    int Stop();
    int Reset();
    int SetEventHandle(IntPtr eventHandle);
    int GetService(ref Guid riid, [MarshalAs(UnmanagedType.IUnknown)] out object ppv);
}

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("C8ADBD64-E71E-48A0-A4DE-185C395CD317")]
public interface IAudioCaptureClient4 {
    int GetBuffer(out IntPtr ppData, out uint pNumFramesToRead, out uint pdwFlags, out ulong pu64DevicePosition, out ulong pu64QPCPosition);
    int ReleaseBuffer(uint numFramesRead);
    int GetNextPacketSize(out uint pNumFramesInNextPacket);
}

public static class RecordUtil {
    public static string RecordDefault(int seconds, string outPath) {
        var en = (IMMDeviceEnumerator4)(new MMDeviceEnumeratorComObject4());
        IMMDevice4 dev; en.GetDefaultAudioEndpoint(EDataFlow4.eCapture, ERole4.eConsole, out dev);
        string id; dev.GetId(out id);
        object obj; Guid iid = new Guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2");
        dev.Activate(ref iid, 23, IntPtr.Zero, out obj);
        var client = (IAudioClient4)obj;
        IntPtr fmtPtr; client.GetMixFormat(out fmtPtr);
        short tag = Marshal.ReadInt16(fmtPtr, 0);
        short channels = Marshal.ReadInt16(fmtPtr, 2);
        int rate = Marshal.ReadInt32(fmtPtr, 4);
        short bits = Marshal.ReadInt16(fmtPtr, 14);
        int hr = client.Initialize(0, 0, 10000000, 0, fmtPtr, IntPtr.Zero);
        if (hr != 0) return "INIT_FAIL hr=" + hr + " id=" + id;
        object svc; Guid capIid = new Guid("C8ADBD64-E71E-48A0-A4DE-185C395CD317");
        client.GetService(ref capIid, out svc);
        var cap = (IAudioCaptureClient4)svc;
        var ms = new MemoryStream();
        client.Start();
        double peak = 0; long frames = 0;
        DateTime end = DateTime.Now.AddSeconds(seconds);
        int bytesPerFrame = (bits / 8) * channels;
        int bytesPerSample = bits / 8;
        while (DateTime.Now < end) {
            uint avail; cap.GetNextPacketSize(out avail);
            if (avail == 0) { Thread.Sleep(10); continue; }
            while (avail > 0) {
                IntPtr data; uint n; uint flags; ulong pos, qpc;
                cap.GetBuffer(out data, out n, out flags, out pos, out qpc);
                int bytes = (int)n * bytesPerFrame;
                byte[] buf = new byte[bytes];
                if ((flags & 2) == 0) { Marshal.Copy(data, buf, 0, bytes); }
                for (int f = 0; f < n; f++) {
                    double acc = 0;
                    for (int c = 0; c < channels; c++) {
                        int off = f * bytesPerFrame + c * bytesPerSample;
                        double v = 0;
                        if (tag == 3 && bits == 32) v = BitConverter.ToSingle(buf, off);
                        else if (bits == 16) v = BitConverter.ToInt16(buf, off) / 32768.0;
                        else if (bits == 32) v = BitConverter.ToInt32(buf, off) / 2147483648.0;
                        acc += v;
                    }
                    double mono = acc / channels;
                    double a = Math.Abs(mono);
                    if (a > peak) peak = a;
                    if (mono > 1) mono = 1; if (mono < -1) mono = -1;
                    short s = (short)(mono * 32767);
                    ms.WriteByte((byte)(s & 0xFF));
                    ms.WriteByte((byte)((s >> 8) & 0xFF));
                }
                frames += n;
                cap.ReleaseBuffer(n);
                cap.GetNextPacketSize(out avail);
            }
        }
        client.Stop();
        byte[] pcm = ms.ToArray();
        using (var fs = new FileStream(outPath, FileMode.Create)) {
            var bw = new BinaryWriter(fs);
            bw.Write(new char[] { 'R', 'I', 'F', 'F' });
            bw.Write(36 + pcm.Length);
            bw.Write(new char[] { 'W', 'A', 'V', 'E' });
            bw.Write(new char[] { 'f', 'm', 't', ' ' });
            bw.Write(16);
            bw.Write((short)1);
            bw.Write((short)1);
            bw.Write(rate);
            bw.Write(rate * 2);
            bw.Write((short)2);
            bw.Write((short)16);
            bw.Write(new char[] { 'd', 'a', 't', 'a' });
            bw.Write(pcm.Length);
            bw.Write(pcm);
            bw.Flush();
        }
        return "peak=" + peak.ToString("F4") + " frames=" + frames + " rate=" + rate + " file=" + outPath + " bytes=" + (pcm.Length + 44) + " id=" + id;
    }
}
'@

Add-Type -TypeDefinition $code -Language CSharp

$job = $null
if ($Wav) {
    $job = Start-Job -ScriptBlock {
        param($w)
        Add-Type -AssemblyName System
        $p = New-Object System.Media.SoundPlayer $w
        Start-Sleep -Milliseconds 1000
        $p.PlaySync()
    } -ArgumentList $Wav
}
$result = [RecordUtil]::RecordDefault($Seconds, $RecOut)
if ($job) { Wait-Job $job -Timeout 5 | Out-Null; Remove-Job $job -Force }
$result | Out-File $Out -Encoding utf8
Write-Output $result
