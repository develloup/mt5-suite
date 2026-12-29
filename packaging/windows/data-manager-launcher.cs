// A Windows GUI-subsystem entry point. No cmd.exe, PowerShell or console
// codepage is involved. The Python bootstrap owns the environment contract.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class DataManagerLauncher
{
    private static void Log(string path, string message)
    {
        if (path != null) File.AppendAllText(path, message + Environment.NewLine, LauncherCommon.Utf8);
    }

    [STAThread]
    private static int Main(string[] args)
    {
        bool check = args.Length == 1 && args[0] == "--check";
        string log = null;
        try
        {
            if (args.Length != 0 && !check) throw new ArgumentException("Unknown Data Manager launcher argument.");
            string root = Directory.GetParent(AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/')).FullName;
            var config = LauncherCommon.ReadJson(Path.Combine(root, "python", "distribution.json"));
            string version = LauncherCommon.Required(config, "version");
            string digest = LauncherCommon.Required(config, "lock_digest");
            LauncherCommon.ValidateIdentity(version, digest);
            object layout;
            bool managed = config.TryGetValue("runtime_layout", out layout) && (string)layout == "marketforge-v1";
            string user = LauncherCommon.UserRoot(version, managed);
            string logs = Path.Combine(user, LauncherCommon.PythonEnvironmentPath(config, "data_manager_logs", Path.Combine("Logs", "DataManager")));
            Directory.CreateDirectory(logs);
            log = Path.Combine(logs, "launcher-" + Guid.NewGuid().ToString("N") + ".log");
            Log(log, "MarketForge " + version + " | " + user);

            string python = LauncherCommon.Interpreter(root, user, config, managed, true);

            var start = new ProcessStartInfo(python);
            start.Arguments = "-X utf8 -I " + LauncherCommon.Quote(Path.Combine(root, "python", "setup.py")) +
                " --root " + LauncherCommon.Quote(root) + " gui --log " + LauncherCommon.Quote(log) + (check ? " --check" : "");
            start.WorkingDirectory = user;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            if (managed) start.EnvironmentVariables["MARKETFORGE_HOME"] = user;
            using (var process = Process.Start(start))
            {
                if (process == null) throw new InvalidOperationException("Could not start Python GUI.");
                process.WaitForExit();
                if (process.ExitCode != 0)
                    throw new InvalidOperationException("Data Manager exited with code " + process.ExitCode + ".");
            }
            Log(log, "Data Manager exited successfully.");
            return 0;
        }
        catch (Exception error)
        {
            try { Log(log, error.ToString()); } catch (Exception) { }
            if (!check)
                MessageBox.Show(error.Message + (log == null ? "" : "\n\nLog: " + log),
                    "MarketForge Data Manager", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
