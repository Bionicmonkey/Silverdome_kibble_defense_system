using System.Diagnostics;
using System.Runtime.InteropServices;

namespace NewDetector.Control;

/// <summary>
/// Static class for best-effort WAV alarm playback.
/// Uses aplay on Linux and winmm on Windows.
/// </summary>
public static class AlarmPlayer
{
    private const int SND_FILENAME = 0x20000;
    private const int SND_ASYNC = 0x1;

    [DllImport("winmm.dll", CharSet = CharSet.Unicode)]
    private static extern bool PlaySound(string pszSound, IntPtr hmod, int flags);

    public static void Play(string wavFile)
    {
        if (string.IsNullOrWhiteSpace(wavFile))
        {
            Console.WriteLine("[AlarmPlayer] No alarm file specified");
            return;
        }

        var fullPath = Path.IsPathFullyQualified(wavFile)
            ? wavFile
            : Path.Combine(AppContext.BaseDirectory, wavFile);

        if (!File.Exists(fullPath))
        {
            Console.WriteLine($"[AlarmPlayer] Alarm file not found: {fullPath}");
            return;
        }

        try
        {
            Console.WriteLine($"[AlarmPlayer] Playing: {wavFile}");

            if (OperatingSystem.IsWindows())
            {
                PlaySound(fullPath, IntPtr.Zero, SND_FILENAME | SND_ASYNC);
            }
            else if (OperatingSystem.IsLinux())
            {
                var startInfo = new ProcessStartInfo
                {
                    FileName = "aplay",
                    UseShellExecute = false,
                    CreateNoWindow = true
                };
                startInfo.ArgumentList.Add(fullPath);

                if (Process.Start(startInfo) == null)
                    Console.WriteLine("[AlarmPlayer] Failed to start aplay");
            }
            else
            {
                Console.WriteLine("[AlarmPlayer] Unsupported audio platform");
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[AlarmPlayer] Error playing alarm '{wavFile}': {ex.Message}");
        }
    }
}
