// Console-subsystem launcher; compiled once and installed under every CLI name.
// Invoke the selected venv directly, preserving arguments, cwd, console and exit status.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text.RegularExpressions;

internal static class CliLauncher
{
    private static int Main(string[] args)
    {
        try
        {
            string executable = Process.GetCurrentProcess().MainModule.FileName;
            string root = Directory.GetParent(Path.GetDirectoryName(executable)).FullName;
            string entry = Path.GetFileNameWithoutExtension(executable);
            var config = LauncherCommon.ReadJson(Path.Combine(root, "python", "distribution.json"));
            string version = LauncherCommon.Required(config, "version"), digest = LauncherCommon.Required(config, "lock_digest");
            LauncherCommon.ValidateIdentity(version, digest);
            if (LauncherCommon.Required(config, "runtime_layout") != "marketforge-v1")
                throw new InvalidDataException("Invalid MarketForge installation layout.");
            var entries = config["entry_points"] as Dictionary<string, object>;
            string selected = null;
            if (entries != null)
                foreach (string name in entries.Keys)
                    if (String.Equals(name, entry, StringComparison.OrdinalIgnoreCase))
                    {
                        if (selected != null) throw new InvalidDataException("Ambiguous MarketForge entry point.");
                        selected = name;
                    }
            if (selected == null || !Regex.IsMatch(selected, @"^[A-Za-z0-9][A-Za-z0-9_-]*$"))
                throw new InvalidDataException("Unknown MarketForge entry point: " + entry);
            string user = LauncherCommon.UserRoot(version, true);
            string python = LauncherCommon.Interpreter(root, user, config, true, false);

            var launch = new List<string> { "-X", "utf8", "-I", Path.Combine(root, "python", "setup.py"),
                                             "--root", root, "dispatch", selected, "--" };
            launch.AddRange(args);
            var quoted = new List<string>();
            foreach (string value in launch) quoted.Add(LauncherCommon.Quote(value));
            var start = new ProcessStartInfo(python);
            start.Arguments = String.Join(" ", quoted.ToArray());
            start.UseShellExecute = false;
            start.WorkingDirectory = Environment.CurrentDirectory;
            // Bind the data root, but retain inherited workspace variables
            // until the Python dispatcher's common isolation routine filters them.
            start.EnvironmentVariables["MARKETFORGE_HOME"] = user;
            ConsoleCancelEventHandler cancel = delegate(object sender, ConsoleCancelEventArgs e) { e.Cancel = true; };
            Console.CancelKeyPress += cancel;
            try
            {
                using (var process = Process.Start(start))
                {
                    if (process == null) throw new InvalidOperationException("Could not start MarketForge Python.");
                    process.WaitForExit();
                    return process.ExitCode;
                }
            }
            finally { Console.CancelKeyPress -= cancel; }
        }
        catch (Exception error)
        {
            Console.Error.WriteLine("MarketForge: " + error.Message);
            return 1;
        }
    }
}
