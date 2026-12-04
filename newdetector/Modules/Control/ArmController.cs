using System.Diagnostics;
using NewDetector.Config;
using NewDetector.State;

namespace NewDetector.Control;

public static class ArmController
{
    private const int DefaultOpenPosition = 1700;
    private const int DefaultClosedPosition = 0;
    private const double DefaultWaitAfterMoveSeconds = 10.0;

    private record ArmControllerConfig(int OpenPosition, int ClosedPosition, int WaitMs);

    private static readonly Lazy<ArmControllerConfig> s_config = new(LoadConfig);

    private static ArmControllerConfig LoadConfig()
    {
        try
        {
            var arm = ConfigLoader.LoadSystem().Arm;
            if (arm != null)
            {
                int openPos = arm.OpenPosition > 0 ? arm.OpenPosition : DefaultOpenPosition;
                int closedPos = arm.ClosedPosition >= 0 ? arm.ClosedPosition : DefaultClosedPosition;
                double waitSec = arm.WaitAfterMoveSeconds > 0 ? arm.WaitAfterMoveSeconds : DefaultWaitAfterMoveSeconds;
                return new ArmControllerConfig(openPos, closedPos, (int)(waitSec * 1000));
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[ArmController] Warning: failed to load ArmConfig from system.json: {ex.Message} — using defaults");
        }

        return new ArmControllerConfig(DefaultOpenPosition, DefaultClosedPosition, (int)(DefaultWaitAfterMoveSeconds * 1000));
    }

    private static DateTime s_lastCloseUtc = DateTime.MinValue;
    private const int CloseCooldownSeconds = 60;

    public static void resettimer()
    {
        s_lastCloseUtc = DateTime.UtcNow;
    }

    public static void OpenAsync()
    {
        var currentState = StateManager.GetArmState();
        if (currentState.Equals("open", StringComparison.OrdinalIgnoreCase))
        {
            Console.WriteLine("[ArmController] Arm already open — skipping movement");
            return;
        }

        var now = DateTime.UtcNow;
        if ((now - s_lastCloseUtc) < TimeSpan.FromSeconds(CloseCooldownSeconds))
        {
            Console.WriteLine($"[ArmController] Open blocked by cooldown (last close {(int)(now - s_lastCloseUtc).TotalSeconds}s ago, {CloseCooldownSeconds}s window active)");
            return;
        }

        var config = s_config.Value;
        Console.WriteLine($"[ArmController] Opening arm (moving to position {config.OpenPosition})...");

        if (!IssueMoveSequence(config.OpenPosition, config.WaitMs))
        {
            Console.WriteLine("[ArmController] Arm open sequence failed — state not updated");
            return;
        }

        StateManager.SetArmState("open");
        Console.WriteLine("[ArmController] Arm opened successfully");
    }

    public static void CloseAsync()
    {
        s_lastCloseUtc = DateTime.UtcNow;

        var currentState = StateManager.GetArmState();
        if (currentState.Equals("closed", StringComparison.OrdinalIgnoreCase))
        {
            Console.WriteLine("[ArmController] Arm already closed — skipping movement");
            return;
        }

        var config = s_config.Value;
        Console.WriteLine($"[ArmController] Closing arm (moving to position {config.ClosedPosition})...");

        if (!IssueMoveSequence(config.ClosedPosition, config.WaitMs))
        {
            Console.WriteLine("[ArmController] Arm close sequence failed — state not updated");
            return;
        }

        StateManager.SetArmState("closed");
        Console.WriteLine("[ArmController] Arm closed successfully");
    }

    private static bool IssueMoveSequence(int targetPosition, int waitMs)
    {
        if (targetPosition < 0)
        {
            Console.WriteLine($"[ArmController] Invalid target position: {targetPosition} — must be >= 0");
            return false;
        }

        if (!RunTicCmd("--energize")) return false;
        if (!RunTicCmd("--resume")) return false;
        if (!RunTicCmd($"--position {targetPosition}")) return false;
        if (!RunTicCmd("--exit-safe-start")) return false;

        Console.WriteLine($"[ArmController] Waiting {waitMs / 1000.0:F1}s for arm movement to complete...");
        Thread.Sleep(waitMs);

        return RunTicCmd("--deenergize");
    }

    private static bool RunTicCmd(string arguments)
    {
        Console.WriteLine($"[ArmController] Running ticcmd: {arguments}");

        try
        {
            var startInfo = new ProcessStartInfo
            {
                FileName = "ticcmd",
                Arguments = arguments,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };

            using var process = Process.Start(startInfo);
            if (process == null)
            {
                Console.WriteLine($"[ArmController] Failed to start ticcmd with args: {arguments}");
                return false;
            }

            var output = process.StandardOutput.ReadToEnd();
            var error = process.StandardError.ReadToEnd();
            process.WaitForExit();

            if (output.Length > 0) Console.WriteLine($"[ArmController] ticcmd output: {output.Trim()}");

            if (process.ExitCode != 0)
            {
                Console.WriteLine($"[ArmController] Error running ticcmd {arguments}: exit code {process.ExitCode} — {error.Trim()}");
                return false;
            }

            Console.WriteLine($"[ArmController] ticcmd {arguments} succeeded");
            return true;
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[ArmController] Exception running ticcmd {arguments}: {ex.Message}");
            return false;
        }
    }
}
