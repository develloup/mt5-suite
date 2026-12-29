// Shared Windows launcher identity, data-root and interpreter selection.
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using Microsoft.Win32;

internal static class LauncherCommon
{
    internal static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);

    internal static Dictionary<string, object> ReadJson(string path)
    {
        return new JavaScriptSerializer { MaxJsonLength = Int32.MaxValue }
            .Deserialize<Dictionary<string, object>>(File.ReadAllText(path, Utf8));
    }

    internal static string Required(Dictionary<string, object> value, string key)
    {
        object item;
        if (!value.TryGetValue(key, out item) || !(item is string) || String.IsNullOrEmpty((string)item))
            throw new InvalidDataException("Invalid MarketForge configuration: " + key);
        return (string)item;
    }

    internal static string AbsolutePath(string path)
    {
        if (!Regex.IsMatch(path, @"^(?:[A-Za-z]:[\\/]|\\\\[^\\/]+[\\/][^\\/]+)"))
            throw new InvalidDataException("Expected an absolute Windows path: " + path);
        return Path.GetFullPath(path);
    }

    internal static string UserRoot(string version, bool managed)
    {
        string root = managed ? Environment.GetEnvironmentVariable("MARKETFORGE_HOME") : null;
        if (managed && String.IsNullOrEmpty(root))
        {
            using (var hive = RegistryKey.OpenBaseKey(RegistryHive.CurrentUser, RegistryView.Registry64))
            using (var key = hive.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-" + version))
            {
                if (key != null && key.GetValue("DataRoot") != null)
                {
                    if (key.GetValueKind("DataRoot") != RegistryValueKind.String)
                        throw new InvalidDataException("Invalid registered MarketForge data root.");
                    root = key.GetValue("DataRoot") as string;
                    if (String.IsNullOrEmpty(root)) throw new InvalidDataException("Empty registered MarketForge data root.");
                }
            }
        }
        if (String.IsNullOrEmpty(root))
        {
            string local = Environment.GetEnvironmentVariable("LOCALAPPDATA");
            if (String.IsNullOrEmpty(local)) throw new InvalidDataException("LOCALAPPDATA is missing.");
            root = Path.Combine(local, "MarketForge");
        }
        return AbsolutePath(root);
    }

    internal static bool Contained(string path, string parent)
    {
        return path.StartsWith(parent.TrimEnd('\\', '/') + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase);
    }

    internal static void RejectReparseBelow(string path, string parent)
    {
        // Venvs are created with ordinary directories/files on Windows.
        // Do not execute a redirected interpreter through a junction/symlink.
        while (Contained(path, parent))
        {
            if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                throw new InvalidDataException("Environment pointer escaped its installation through a reparse point.");
            path = Path.GetDirectoryName(path);
        }
    }

    // Standard Windows CRT argument quoting: double runs of backslashes
    // preceding a literal quote or the closing quote. Empty strings survive.
    internal static string Quote(string value)
    {
        var result = new StringBuilder("\"");
        int slashes = 0;
        foreach (char character in value)
        {
            if (character == '\\') { slashes++; continue; }
            if (character == '"') { result.Append('\\', slashes * 2 + 1); result.Append('"'); }
            else { result.Append('\\', slashes); result.Append(character); }
            slashes = 0;
        }
        result.Append('\\', slashes * 2);
        return result.Append('"').ToString();
    }

    internal static void ValidateIdentity(string version, string digest)
    {
        if (!Regex.IsMatch(version, @"^v[0-9]+\.[0-9]+\.[0-9]+(?:-rc[0-9]+)?$") ||
            !Regex.IsMatch(digest, @"^[a-f0-9]{64}$"))
            throw new InvalidDataException("Invalid MarketForge installation identity.");
    }

    internal static string PythonEnvironmentPath(Dictionary<string, object> config, string key, string legacy)
    {
        object projection;
        if (!config.TryGetValue("python_environment", out projection))
        {
            if (config.ContainsKey("workspace_layout"))
                throw new InvalidDataException("Missing Suite Python path projection.");
            return legacy;
        }
        string relative = Required((Dictionary<string, object>)projection, key);
        foreach (string part in relative.Split('/'))
            if (!Regex.IsMatch(part, @"^(?:[A-Za-z0-9][A-Za-z0-9._-]*|\.venv)$") || part.EndsWith("."))
                throw new InvalidDataException("Invalid Suite Python path: " + key);
        return relative.Replace('/', Path.DirectorySeparatorChar);
    }

    internal static string Interpreter(string root, string user, Dictionary<string, object> config, bool managed, bool windowed)
    {
        string version = Required(config, "version"), digest = Required(config, "lock_digest");
        string key = version + "-" + digest.Substring(0, 16);
        string pointer = Path.Combine(user, PythonEnvironmentPath(config, "pointer",
            Path.Combine(managed ? "Config" : "", "installations", key, "python-env.txt")));
        if (!File.Exists(pointer)) throw new InvalidOperationException("Python tools are not configured. Run marketforge-python-setup first.");
        RejectReparseBelow(pointer, user);
        string target = AbsolutePath(File.ReadAllText(pointer, Utf8).Trim());
        string parent = Path.GetFullPath(Path.Combine(user, PythonEnvironmentPath(config, "venv_directory", Path.Combine(managed ? ".venv" : "venvs", key))));
        if (!Contained(target, parent)) throw new InvalidDataException("Environment pointer escaped its installation.");
        RejectReparseBelow(target, user);
        string marker = Path.Combine(target, PythonEnvironmentPath(config, "marker", "marketforge-environment.json"));
        RejectReparseBelow(marker, target);
        var state = ReadJson(marker);
        if (Required(state, "version") != version || Required(state, "lock_digest") != digest)
            throw new InvalidDataException("Python environment belongs to another Suite baseline.");
        if (managed && config.ContainsKey("dukascopy_node") &&
            !String.Equals(AbsolutePath(Required(state, "installation_root")), root, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Python environment belongs to another installation directory.");
        string python = Path.Combine(target, "Scripts", windowed ? "pythonw.exe" : "python.exe");
        if (!File.Exists(python)) throw new InvalidOperationException("Python environment is incomplete. Run marketforge-python-setup.");
        RejectReparseBelow(python, target);
        return python;
    }
}
